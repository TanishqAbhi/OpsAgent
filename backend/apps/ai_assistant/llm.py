from django.conf import settings
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI


class LLMConfigurationError(Exception):
    """Raised when the configured LLM provider or API key is missing/invalid."""


class LLMExecutionError(Exception):
    """Raised when an upstream LLM provider call fails."""


class LLMRateLimitError(LLMExecutionError):
    """Raised when the upstream LLM provider returns quota or rate-limit errors."""


def get_chat_llm():
    provider = getattr(settings, "AI_PROVIDER", "gemini").strip().lower()

    if provider == "gemini":
        api_key = getattr(settings, "GEMINI_API_KEY", "").strip()
        model_name = getattr(settings, "GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
        if not api_key:
            raise LLMConfigurationError(
                "GEMINI_API_KEY is not configured in backend/.env."
            )
        llm = ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=api_key,
            timeout=30,
            max_retries=1,
        )
        return llm, "gemini", model_name

    if provider == "openai":
        api_key = getattr(settings, "OPENAI_API_KEY", "").strip()
        model_name = getattr(settings, "OPENAI_MODEL", "gpt-4o-mini").strip()
        if not api_key:
            raise LLMConfigurationError(
                "OPENAI_API_KEY is not configured in backend/.env."
            )
        llm = ChatOpenAI(
            model=model_name,
            api_key=api_key,
            temperature=0,
            timeout=30,
            max_retries=1,
        )
        return llm, "openai", model_name

    raise LLMConfigurationError(
        f"Unsupported AI_PROVIDER '{provider}'. Expected 'gemini' or 'openai'."
    )


def classify_llm_error(exc, provider, model_name):
    """Convert upstream SDK exceptions into safe, actionable user-facing errors."""
    raw = f"{type(exc).__name__}: {exc}".lower()

    if (
        "api_key_invalid" in raw
        or "api key not valid" in raw
        or "invalid_api_key" in raw
        or "incorrect api key" in raw
        or "401" in raw
        or "403" in raw
        or "permission_denied" in raw
        or "authentication" in raw
    ):
        return LLMConfigurationError(
            f"The configured {provider} API key was rejected or lacks permission."
        )

    if (
        "not_found" in raw
        or "404" in raw
        or "modelnotfound" in raw
        or "is not found" in raw
        or "no longer available" in raw
    ):
        return LLMConfigurationError(
            f"Configured {provider} model '{model_name}' is unavailable. Update the model setting in backend/.env."
        )

    if (
        "429" in raw
        or "resource_exhausted" in raw
        or "quota" in raw
        or "rate limit" in raw
        or "ratelimit" in raw
    ):
        return LLMRateLimitError(
            f"{provider.title()} quota or rate limit exceeded. Please wait and try again."
        )

    if "timeout" in raw or "timed out" in raw:
        return LLMExecutionError(
            f"Timed out waiting for {provider.title()} API response. Please try again."
        )

    if (
        "connect" in raw
        or "network" in raw
        or "dns" in raw
        or "ssl" in raw
        or "name or service not known" in raw
    ):
        return LLMExecutionError(
            f"Unable to reach {provider.title()} API. Check internet connectivity and try again."
        )

    return LLMExecutionError(
        f"{provider.title()} failed to process the request ({type(exc).__name__})."
    )


def extract_token_usage(message):
    usage = getattr(message, "usage_metadata", None)
    if isinstance(usage, dict) and usage:
        prompt_tokens = int(usage.get("input_tokens") or 0)
        completion_tokens = int(usage.get("output_tokens") or 0)
        total_tokens = int(
            usage.get("total_tokens") or (prompt_tokens + completion_tokens)
        )
        return {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
        }

    metadata = getattr(message, "response_metadata", None) or {}
    token_usage = metadata.get("token_usage") or metadata.get("usage_metadata") or {}
    prompt_tokens = int(
        token_usage.get("prompt_tokens") or token_usage.get("prompt_token_count") or 0
    )
    completion_tokens = int(
        token_usage.get("completion_tokens")
        or token_usage.get("candidates_token_count")
        or 0
    )
    total_tokens = int(
        token_usage.get("total_tokens")
        or token_usage.get("total_token_count")
        or (prompt_tokens + completion_tokens)
    )
    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
    }


def extract_text_content(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
        return "\n".join(parts).strip()
    return str(content or "")
