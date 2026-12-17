import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import { activityLogsApi } from "../api/services";
import { extractApiError } from "../api/client";
import {
  Badge,
  Button,
  Card,
  DataTable,
  ErrorAlert,
  LoadingState,
  PageHeader,
  Pagination,
} from "../components/ui";
import { formatDateTime } from "../utils/formatters";

export function ActivityLogsPage() {
  const [logs, setLogs] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [actorFilter, setActorFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadLogs = async (targetPage = page) => {
    setLoading(true);
    setError("");
    try {
      const params = { page: targetPage };
      if (search.trim()) params.search = search.trim();
      if (actorFilter) params.actor_type = actorFilter;
      if (statusFilter) params.status = statusFilter;

      const res = await activityLogsApi.list(params);
      setLogs(res.data?.results || []);
      setTotalCount(res.data?.count || 0);
    } catch (err) {
      setError(extractApiError(err, "Failed to load activity logs."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadLogs(page);
  }, [page, actorFilter, statusFilter]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Activity & AI Audit Logs"
        description="Immutable record of user operations, human approval decisions, and AI agent actions."
      />

      {error && <ErrorAlert message={error} onDismiss={() => setError("")} />}

      <Card>
        <div className="flex flex-wrap items-center gap-3 border-b border-zinc-800/80 p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setPage(1);
              loadLogs(1);
            }}
            className="flex flex-1 items-center gap-2"
          >
            <div className="relative min-w-[200px] flex-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-500" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search action, target, username..."
                className="w-full rounded-lg border border-zinc-800 bg-[#09090b] py-2 pl-9 pr-3 text-sm text-zinc-100 placeholder-zinc-500 focus:border-red-500/60 focus:outline-none"
              />
            </div>
            <Button type="submit" variant="secondary">
              Search
            </Button>
          </form>

          <select
            value={actorFilter}
            onChange={(e) => {
              setPage(1);
              setActorFilter(e.target.value);
            }}
            className="rounded-lg border border-zinc-800 bg-[#09090b] px-3 py-2 text-sm text-zinc-200 focus:outline-none"
          >
            <option value="">All Actors</option>
            <option value="user">User</option>
            <option value="ai_agent">AI Agent</option>
            <option value="system">System</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) => {
              setPage(1);
              setStatusFilter(e.target.value);
            }}
            className="rounded-lg border border-zinc-800 bg-[#09090b] px-3 py-2 text-sm text-zinc-200 focus:outline-none"
          >
            <option value="">All Outcomes</option>
            <option value="success">Success</option>
            <option value="rejected">Rejected</option>
            <option value="failed">Failed</option>
          </select>
        </div>

        {loading ? (
          <LoadingState message="Loading audit logs..." />
        ) : (
          <>
            <DataTable
              data={logs}
              emptyMessage="No activity logs recorded yet."
              columns={[
                {
                  key: "created_at",
                  label: "Timestamp",
                  render: (row) => (
                    <span className="text-xs text-zinc-400">
                      {formatDateTime(row.created_at)}
                    </span>
                  ),
                },
                {
                  key: "username",
                  label: "User",
                  render: (row) => row.username || "System",
                },
                {
                  key: "actor_type",
                  label: "Actor",
                  render: (row) => (
                    <Badge tone={row.actor_type === "ai_agent" ? "info" : "neutral"}>
                      {row.actor_type.replace("_", " ")}
                    </Badge>
                  ),
                },
                { key: "action", label: "Action" },
                {
                  key: "target_type",
                  label: "Target",
                  render: (row) =>
                    row.target_type
                      ? `${row.target_type} ${row.target_id ? `#${row.target_id}` : ""}`
                      : "—",
                },
                {
                  key: "status",
                  label: "Status",
                  render: (row) => <Badge>{row.status}</Badge>,
                },
              ]}
            />
            <Pagination page={page} totalCount={totalCount} onPageChange={setPage} />
          </>
        )}
      </Card>
    </div>
  );
}
