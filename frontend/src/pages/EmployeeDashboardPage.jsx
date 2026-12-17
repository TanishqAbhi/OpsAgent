import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bot,
  CheckSquare,
  Clock,
  DollarSign,
  RefreshCw,
  ShieldCheck,
  ShoppingCart,
} from "lucide-react";
import { approvalsApi, dashboardApi, tasksApi } from "../api/services";
import { extractApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import {
  Badge,
  Button,
  Card,
  CardHeader,
  CardTitle,
  DataTable,
  ErrorAlert,
  LoadingState,
  PageHeader,
  StatCard,
  SuccessAlert,
} from "../components/ui";
import { formatCurrency, formatDate } from "../utils/formatters";

export function EmployeeDashboardPage() {
  const { user } = useAuth();
  const [overview, setOverview] = useState(null);
  const [tasks, setTasks] = useState([]);
  const [approvals, setApprovals] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadData = async () => {
    setLoading(true);
    setError("");
    try {
      const [overviewRes, tasksRes, approvalsRes] = await Promise.all([
        dashboardApi.getOverview(),
        tasksApi.list(),
        approvalsApi.list(),
      ]);
      setOverview(overviewRes.data);
      setTasks(tasksRes.data?.results || []);
      setApprovals(approvalsRes.data?.results || []);
    } catch (err) {
      setError(extractApiError(err, "Failed to load employee workspace."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleMarkComplete = async (taskId) => {
    setError("");
    setSuccess("");
    try {
      await tasksApi.update(taskId, { status: "completed" });
      setSuccess("Task marked as completed.");
      loadData();
    } catch (err) {
      setError(extractApiError(err, "Could not update task status."));
    }
  };

  if (loading) return <LoadingState message="Loading your workspace..." />;

  if (error && !overview) {
    return (
      <div className="space-y-4">
        <PageHeader
          title={`Welcome back, ${user?.full_name || user?.username}`}
          description="Track your assigned tasks, recent business transactions, and approval requests."
          actions={
            <Button variant="outline" size="sm" onClick={loadData}>
              <RefreshCw className="h-3.5 w-3.5" />
              Retry
            </Button>
          }
        />
        <ErrorAlert message={error} />
      </div>
    );
  }

  const summary = overview?.summary || {};
  const myOpenTasks = tasks.filter(
    (t) => t.status === "pending" || t.status === "in_progress"
  ).length;
  const myCompletedTasks = tasks.filter((t) => t.status === "completed").length;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Welcome back, ${user?.full_name || user?.username}`}
        description="Track your assigned tasks, recent business transactions, and approval requests."
        actions={
          <>
            <Button variant="outline" size="sm" onClick={loadData}>
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </Button>
            <Link to="/ai-assistant">
              <Button size="sm">
                <Bot className="h-3.5 w-3.5" />
                Open AI Assistant
              </Button>
            </Link>
          </>
        }
      />

      {error && <ErrorAlert message={error} onDismiss={() => setError("")} />}
      {success && <SuccessAlert message={success} onDismiss={() => setSuccess("")} />}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="My Open Tasks"
          value={myOpenTasks}
          subtitle={`${myCompletedTasks} completed`}
          icon={Clock}
          accent
        />
        <StatCard
          title="My Approval Requests"
          value={approvals.length}
          subtitle={`${approvals.filter((a) => a.status === "pending").length} awaiting admin`}
          icon={ShieldCheck}
        />
        <StatCard
          title="This Month Sales"
          value={summary.current_month_sales ?? 0}
          subtitle={formatCurrency(summary.current_month_revenue)}
          icon={ShoppingCart}
        />
        <StatCard
          title="Pending Customer Payments"
          value={formatCurrency(summary.total_pending_payments)}
          subtitle={`${summary.customers_with_pending_payments ?? 0} customers`}
          icon={DollarSign}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle subtitle="Tasks assigned to you or created by you">
              My Assigned Tasks
            </CardTitle>
            <Link to="/tasks" className="text-xs text-red-400 hover:text-red-300">
              View all tasks
            </Link>
          </CardHeader>
          <DataTable
            data={tasks.slice(0, 6)}
            emptyMessage="No tasks assigned to you yet."
            columns={[
              { key: "title", label: "Task" },
              {
                key: "priority",
                label: "Priority",
                render: (row) => <Badge>{row.priority}</Badge>,
              },
              {
                key: "status",
                label: "Status",
                render: (row) => <Badge>{row.status.replace("_", " ")}</Badge>,
              },
              {
                key: "due_date",
                label: "Due",
                render: (row) => formatDate(row.due_date),
              },
              {
                key: "actions",
                label: "",
                render: (row) =>
                  row.status !== "completed" && row.status !== "cancelled" ? (
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => handleMarkComplete(row.id)}
                    >
                      <CheckSquare className="h-3.5 w-3.5" />
                      Complete
                    </Button>
                  ) : null,
              },
            ]}
          />
        </Card>

        <Card>
          <CardHeader>
            <CardTitle subtitle="Latest transactions recorded across the business">
              Recent Sales Activity
            </CardTitle>
            <Link to="/sales" className="text-xs text-red-400 hover:text-red-300">
              Record sale
            </Link>
          </CardHeader>
          <DataTable
            data={overview?.recent_transactions || []}
            emptyMessage="No sales recorded yet."
            columns={[
              { key: "invoice_number", label: "Invoice" },
              { key: "customer_name", label: "Customer" },
              {
                key: "total_amount",
                label: "Amount",
                render: (row) => formatCurrency(row.total_amount),
              },
              {
                key: "payment_status",
                label: "Payment",
                render: (row) => <Badge>{row.payment_status}</Badge>,
              },
            ]}
          />
        </Card>
      </div>
    </div>
  );
}
