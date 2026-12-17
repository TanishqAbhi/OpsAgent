import logging
import re
import time
from datetime import date, datetime
from decimal import Decimal
import sqlparse
from django.conf import settings
from django.db import connection, transaction
from sqlparse import tokens as T
from sqlparse.sql import Function, Identifier, IdentifierList, Parenthesis, Where

from apps.activity_logs.models import ActivityLog
from apps.activity_logs.services import log_activity

from .llm import (
    classify_llm_error,
    extract_text_content,
    extract_token_usage,
    get_chat_llm,
)
from .models import AIUsageLog

logger = logging.getLogger(__name__)


class SQLValidationError(Exception):
    """Raised when an SQL query violates read-only or schema restrictions."""


BASE_APPROVED_SCHEMA = {
    "customers_customer": {
        "id",
        "name",
        "email",
        "phone",
        "company",
        "address",
        "status",
        "created_at",
        "updated_at",
    },
    "products_product": {
        "id",
        "sku",
        "name",
        "category",
        "description",
        "unit_price",
        "cost_price",
        "stock_quantity",
        "low_stock_threshold",
        "is_active",
        "created_at",
    },
    "sales_sale": {
        "id",
        "invoice_number",
        "customer_id",
        "employee_id",
        "sale_date",
        "status",
        "payment_status",
        "total_amount",
        "paid_amount",
        "created_at",
    },
    "sales_saleitem": {
        "id",
        "sale_id",
        "product_id",
        "quantity",
        "unit_price",
        "line_total",
    },
    "employees_employee": {
        "id",
        "employee_code",
        "full_name",
        "email",
        "department",
        "position",
        "status",
        "hire_date",
        "monthly_sales_target",
    },
}

ADMIN_ONLY_SCHEMA = {
    "tasks_task": {
        "id",
        "title",
        "status",
        "priority",
        "due_date",
        "assigned_to_id",
        "customer_id",
        "completed_at",
        "created_at",
    },
    "tasks_approvalrequest": {
        "id",
        "action_type",
        "title",
        "status",
        "requested_by_id",
        "reviewed_by_id",
        "reviewed_at",
        "created_at",
    },
    "activity_logs_activitylog": {
        "id",
        "user_id",
        "actor_type",
        "action",
        "target_type",
        "target_id",
        "status",
        "created_at",
    },
}

FORBIDDEN_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "TRUNCATE",
    "CREATE",
    "REPLACE",
    "ATTACH",
    "DETACH",
    "PRAGMA",
    "VACUUM",
    "REINDEX",
    "EXEC",
    "EXECUTE",
    "GRANT",
    "REVOKE",
    "COPY",
    "CALL",
    "LOAD",
    "INTO",
    "UNION",
    "EXPLAIN",
    "ANALYZE",
    "SET",
    "MERGE",
    "WITH",
}

FORBIDDEN_FUNCTIONS = {
    "PG_SLEEP",
    "PG_READ_FILE",
    "PG_LS_DIR",
    "PG_STAT_FILE",
    "LO_IMPORT",
    "LO_EXPORT",
    "DBLINK",
    "DBLINK_EXEC",
    "LOAD_EXTENSION",
    "LOAD_FILE",
    "RANDOMBLOB",
    "ZEROBLOB",
    "SQLITE_VERSION",
    "SQLITE_SOURCE_ID",
    "SQLITE_COMPILEOPTION_GET",
    "CHAR",
    "UNHEX",
}

FORBIDDEN_IDENTIFIER_PREFIXES = (
    "accounts_",
    "auth_",
    "django_",
    "token_blacklist",
    "ai_assistant",
    "sqlite_",
    "pg_",
    "information_schema",
)

FORBIDDEN_COLUMNS = {
    "password",
    "is_superuser",
    "is_staff",
    "secret",
    "api_key",
    "token",
    "notes",
    "payload",
    "execution_result",
    "details",
}


def get_allowed_schema_for_user(user):
    schema = {table: set(cols) for table, cols in BASE_APPROVED_SCHEMA.items()}
    if getattr(user, "is_admin_role", False):
        for table, cols in ADMIN_ONLY_SCHEMA.items():
            schema[table] = set(cols)
    return schema


def format_schema_for_prompt(user):
    schema = get_allowed_schema_for_user(user)
    lines = []
    for table, cols in schema.items():
        lines.append(f"- {table} ({', '.join(sorted(cols))})")
    return "\n".join(lines)


def _strip_sql_markdown(raw_sql):
    cleaned = raw_sql.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:sql)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _extract_tables_and_aliases(parsed):
    """Extract table names and aliases referenced in FROM and JOIN clauses."""
    tables = {}
    tokens = [t for t in parsed.flatten() if not t.is_whitespace]
    # Walk statement tokens to capture FROM/JOIN table references cleanly.
    sub_tokens = [t for t in parsed.tokens if not t.is_whitespace]
    expect_table = False
    for token in sub_tokens:
        if token.ttype in (T.Keyword,) and token.value.upper() in (
            "FROM",
            "JOIN",
            "INNER JOIN",
            "LEFT JOIN",
            "LEFT OUTER JOIN",
            "RIGHT JOIN",
            "CROSS JOIN",
        ):
            expect_table = True
            continue

        if expect_table:
            expect_table = False
            if isinstance(token, IdentifierList):
                for ident in token.get_identifiers():
                    real_name = ident.get_real_name()
                    alias = ident.get_alias() or real_name
                    if real_name:
                        tables[alias.lower()] = real_name.lower()
            elif isinstance(token, Identifier):
                real_name = token.get_real_name()
                alias = token.get_alias() or real_name
                if real_name:
                    tables[alias.lower()] = real_name.lower()
            elif isinstance(token, Parenthesis):
                raise SQLValidationError("Subqueries in FROM/JOIN are not permitted.")
            else:
                tables[token.value.lower()] = token.value.lower()

    # Also inspect nested parentheses (e.g. WHERE ... IN (SELECT ...)) for disallowed tables
    for token in parsed.tokens:
        if isinstance(token, (Parenthesis, Where)):
            nested_text = token.value.lower()
            for prefix in FORBIDDEN_IDENTIFIER_PREFIXES:
                if prefix in nested_text:
                    raise SQLValidationError(
                        f"Access to restricted schema object '{prefix}*' is denied."
                    )
            if re.search(r"\b(from|join)\b", nested_text):
                raise SQLValidationError("Nested subqueries with FROM/JOIN are not allowed.")

    return tables


def _check_tokens_for_safety(parsed, allowed_schema, alias_to_table):
    for token in parsed.flatten():
        if token.ttype in (T.Comment.Single, T.Comment.Multiline):
            raise SQLValidationError("SQL comments are not allowed.")

        if token.ttype in T.String:
            continue

        upper_val = token.value.upper()
        if token.ttype in (T.Keyword, T.Keyword.DML, T.Keyword.DDL) and upper_val in FORBIDDEN_KEYWORDS:
            raise SQLValidationError(f"Forbidden SQL keyword detected: {upper_val}")

        if token.ttype == T.Wildcard:
            # Allow COUNT(*) only; block SELECT * or table.*
            parent = getattr(token, "parent", None)
            grandparent = getattr(parent, "parent", None)
            is_count_star = (
                isinstance(grandparent, Function)
                and grandparent.get_name().upper() == "COUNT"
                and str(parent).replace(" ", "") == "(*)"
            )
            if not is_count_star:
                raise SQLValidationError(
                    "Wildcard '*' selection is not allowed; select explicit columns."
                )

        if token.ttype == T.Name:
            lower_val = token.value.lower()
            for prefix in FORBIDDEN_IDENTIFIER_PREFIXES:
                if lower_val.startswith(prefix):
                    raise SQLValidationError(f"Access to table '{lower_val}' is not allowed.")
            if lower_val in FORBIDDEN_COLUMNS:
                raise SQLValidationError(f"Access to column '{lower_val}' is not allowed.")

    # Collect declared output aliases (e.g. SUM(x) AS total_spent) and allowed columns for referenced tables.
    referenced_tables = set(alias_to_table.values())
    allowed_columns_union = set()
    for tbl in referenced_tables:
        allowed_columns_union |= allowed_schema.get(tbl, set())

    output_aliases = set()
    function_names = set()

    def collect_aliases_and_functions(node):
        if isinstance(node, Function):
            fname = node.get_name()
            if fname:
                upper_fname = fname.upper()
                if upper_fname in FORBIDDEN_FUNCTIONS:
                    raise SQLValidationError(
                        f"SQL function '{fname}' is not permitted."
                    )
                function_names.add(fname.lower())
        if isinstance(node, Identifier):
            alias = node.get_alias()
            if alias:
                output_aliases.add(alias.lower())
        if hasattr(node, "tokens"):
            for child in node.tokens:
                collect_aliases_and_functions(child)

    collect_aliases_and_functions(parsed)

    # Validate both qualified (table.column / alias.column) and unqualified column references.
    def walk_identifiers(node):
        if isinstance(node, Identifier):
            parent_name = node.get_parent_name()
            col_name = node.get_real_name()
            has_function = any(isinstance(t, Function) for t in node.tokens)

            if parent_name and col_name:
                table_key = alias_to_table.get(parent_name.lower(), parent_name.lower())
                if table_key not in allowed_schema:
                    raise SQLValidationError(f"Table or alias '{parent_name}' is not allowed.")
                if col_name.lower() not in allowed_schema[table_key]:
                    raise SQLValidationError(
                        f"Column '{col_name}' is not approved on table '{table_key}'."
                    )
            elif col_name and not has_function:
                lower_col = col_name.lower()
                is_table_or_alias = (
                    lower_col in alias_to_table
                    or lower_col in referenced_tables
                    or lower_col in output_aliases
                    or lower_col in function_names
                )
                if not is_table_or_alias and lower_col not in allowed_columns_union:
                    raise SQLValidationError(
                        f"Column '{col_name}' is not approved for the referenced table(s)."
                    )
        if hasattr(node, "tokens"):
            for child in node.tokens:
                walk_identifiers(child)

    walk_identifiers(parsed)


def validate_sql_query(raw_sql, user):
    if not raw_sql or not isinstance(raw_sql, str):
        raise SQLValidationError("SQL query must be a non-empty string.")

    cleaned = _strip_sql_markdown(raw_sql).rstrip(";").strip()
    if not cleaned:
        raise SQLValidationError("SQL query is empty.")

    if ";" in cleaned:
        raise SQLValidationError("Multiple SQL statements are not allowed.")

    if "--" in cleaned or "/*" in cleaned or "*/" in cleaned:
        raise SQLValidationError("SQL comments are not allowed.")

    statements = sqlparse.parse(cleaned)
    if len(statements) != 1:
        raise SQLValidationError("Exactly one SQL SELECT statement is required.")

    parsed = statements[0]
    if parsed.get_type() != "SELECT":
        raise SQLValidationError("Only read-only SELECT queries are permitted.")

    allowed_schema = get_allowed_schema_for_user(user)
    alias_to_table = _extract_tables_and_aliases(parsed)
    if not alias_to_table:
        raise SQLValidationError("Query must reference an approved table in FROM.")

    for table_name in alias_to_table.values():
        if table_name not in allowed_schema:
            raise SQLValidationError(
                f"Table '{table_name}' is not approved for your role."
            )

    _check_tokens_for_safety(parsed, allowed_schema, alias_to_table)

    max_rows = getattr(settings, "AI_SQL_ROW_LIMIT", 50)
    limit_match = re.search(r"\bLIMIT\s+(\d+)\b", cleaned, flags=re.IGNORECASE)
    if limit_match:
        requested_limit = int(limit_match.group(1))
        if requested_limit > max_rows:
            cleaned = re.sub(
                r"\bLIMIT\s+\d+\b",
                f"LIMIT {max_rows}",
                cleaned,
                count=1,
                flags=re.IGNORECASE,
            )
    else:
        cleaned = f"{cleaned} LIMIT {max_rows}"

    return cleaned


def _serialize_value(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def execute_safe_sql(raw_sql, user):
    validated_sql = validate_sql_query(raw_sql, user)
    timeout_seconds = getattr(settings, "AI_SQL_TIMEOUT_SECONDS", 5)

    if connection.vendor == "postgresql":
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION READ ONLY")
                cursor.execute(
                    f"SET LOCAL statement_timeout = {int(timeout_seconds * 1000)}"
                )
                cursor.execute(validated_sql)
                columns = [col[0] for col in cursor.description] if cursor.description else []
                rows = [
                    {col: _serialize_value(val) for col, val in zip(columns, row)}
                    for row in cursor.fetchall()
                ]
    else:
        connection.ensure_connection()
        deadline = time.monotonic() + timeout_seconds
        native_conn = connection.connection

        def _timeout_handler():
            return 1 if time.monotonic() > deadline else 0

        if hasattr(native_conn, "set_progress_handler"):
            native_conn.set_progress_handler(_timeout_handler, 1000)

        try:
            with connection.cursor() as cursor:
                cursor.execute(validated_sql)
                columns = [col[0] for col in cursor.description] if cursor.description else []
                rows = [
                    {col: _serialize_value(val) for col, val in zip(columns, row)}
                    for row in cursor.fetchall()
                ]
        finally:
            if hasattr(native_conn, "set_progress_handler"):
                native_conn.set_progress_handler(None, 0)

    return {
        "sql": validated_sql,
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
    }


def run_sql_assistant(question, user):
    llm, provider, model_name = get_chat_llm()
    schema_text = format_schema_for_prompt(user)
    dialect = "PostgreSQL" if connection.vendor == "postgresql" else "SQLite"
    max_rows = getattr(settings, "AI_SQL_ROW_LIMIT", 50)

    sql_prompt = (
        f"You are a secure business analytics SQL generator for {dialect}.\n"
        f"Generate ONE read-only SELECT query using ONLY these approved tables and columns:\n"
        f"{schema_text}\n\n"
        "Rules:\n"
        "1. Output ONLY raw SQL (no markdown fences, no commentary).\n"
        "2. Only SELECT statements are allowed. Never use INSERT, UPDATE, DELETE, DROP, ALTER, or comments.\n"
        "3. Never use SELECT *; list explicit columns.\n"
        f"4. Include LIMIT {max_rows} or smaller.\n"
        "5. Exclude cancelled sales where appropriate (e.g. status != 'cancelled').\n\n"
        f"User question: {question}"
    )

    total_prompt_tokens = 0
    total_completion_tokens = 0

    try:
        sql_response = llm.invoke(sql_prompt)
    except Exception as exc:
        classified = classify_llm_error(exc, provider, model_name)
        AIUsageLog.objects.create(
            user=user,
            provider=provider,
            model_name=model_name,
            endpoint="sql_assistant",
            status=AIUsageLog.Status.FAILED,
            error_message=str(classified),
        )
        raise classified from exc

    usage_1 = extract_token_usage(sql_response)
    total_prompt_tokens += usage_1["prompt_tokens"]
    total_completion_tokens += usage_1["completion_tokens"]

    generated_sql = extract_text_content(sql_response.content)
    try:
        query_result = execute_safe_sql(generated_sql, user)
    except SQLValidationError as exc:
        log_activity(
            user=user,
            actor_type=ActivityLog.ActorType.AI_AGENT,
            action="sql_query_rejected",
            target_type="sql_assistant",
            status=ActivityLog.Status.REJECTED,
            details={"question": question, "reason": str(exc)},
        )
        raise

    explain_prompt = (
        "Explain the following SQL query results in clear, concise business English.\n"
        f"Question: {question}\n"
        f"Rows returned ({query_result['row_count']}): {query_result['rows'][:20]}\n"
        "Do not invent numbers not present in the rows."
    )

    explanation = ""
    try:
        explain_response = llm.invoke(explain_prompt)
        usage_2 = extract_token_usage(explain_response)
        total_prompt_tokens += usage_2["prompt_tokens"]
        total_completion_tokens += usage_2["completion_tokens"]
        explanation = extract_text_content(explain_response.content)
    except Exception:
        explanation = (
            f"Query executed successfully and returned {query_result['row_count']} row(s)."
        )

    total_tokens = total_prompt_tokens + total_completion_tokens
    AIUsageLog.objects.create(
        user=user,
        provider=provider,
        model_name=model_name,
        endpoint="sql_assistant",
        prompt_tokens=total_prompt_tokens,
        completion_tokens=total_completion_tokens,
        total_tokens=total_tokens,
        status=AIUsageLog.Status.SUCCESS,
    )
    log_activity(
        user=user,
        actor_type=ActivityLog.ActorType.AI_AGENT,
        action="sql_query_executed",
        target_type="sql_assistant",
        status=ActivityLog.Status.SUCCESS,
        details={"question": question, "row_count": query_result["row_count"]},
    )

    return {
        "question": question,
        "sql": query_result["sql"],
        "columns": query_result["columns"],
        "rows": query_result["rows"],
        "row_count": query_result["row_count"],
        "explanation": explanation,
        "token_usage": {
            "prompt_tokens": total_prompt_tokens,
            "completion_tokens": total_completion_tokens,
            "total_tokens": total_tokens,
        },
    }
