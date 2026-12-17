import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Bot,
  CheckSquare,
  DollarSign,
  RefreshCw,
  ShieldCheck,
  ShoppingCart,
  UserCheck,
  Users,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { dashboardApi } from "../api/services";
import { extractApiError } from "../api/client";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  DataTable,
  ErrorAlert,
  LoadingState,
  PageHeader,
  StatCard,
} from "../components/ui";
import { formatCurrency, formatDateTime } from "../utils/formatters";

export function AdminDashboardPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = async () => {
    setLoading(true);
    setError("");
    try {
      const response = await dashboardApi.getOverview();
      setData(response.data);
    } catch (err) {
      setError(extractApiError(err, "Failed to load admin dashboard metrics."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  if (loading) return <LoadingState message="Loading enterprise overview..." />;

  if (error && !data) {
    return (
      <div className="space-y-4">
        <PageHeader
          title="Executive Operations Overview"
          description="Live business metrics, revenue trends, and AI governance across your organization."
          actions={
            <Button variant="outline" size="sm" onClick={loadDashboard}>
              <RefreshCw className="h-3.5 w-3.5" />
              Retry
            </Button>
          }
        />
        <ErrorAlert message={error} />
      </div>
    );
  }

  const summary = data?.summary || {};

  return (
    <div className="space-y-6">
      <PageHeader
        title="Executive Operations Overview"
        description="Live business metrics, revenue trends, and AI governance across your organization."
        actions={
          <>
            <Button variant="outline" size="sm" onClick={loadDashboard}>
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </Button>
            <Link to="/ai-assistant">
              <Button size="sm">
                <Bot className="h-3.5 w-3.5" />
                Ask AI Assistant
              </Button>
            </Link>
          </>
        }
      />

      {error && <ErrorAlert message={error} onDismiss={() => setError("")} />}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="Total Revenue"
          value={formatCurrency(summary.total_revenue)}
          subtitle={`This month: ${formatCurrency(summary.current_month_revenue)}`}
          icon={DollarSign}
          accent
        />
        <StatCard
          title="Total Sales"
          value={summary.total_sales ?? 0}
          subtitle={`Pending payments: ${formatCurrency(summary.total_pending_payments)}`}
          icon={ShoppingCart}
        />
        <StatCard
          title="Customers"
          value={summary.total_customers ?? 0}
          subtitle={`${summary.customers_with_pending_payments ?? 0} with pending balance`}
          icon={Users}
        />
        <StatCard
          title="Employees"
          value={summary.total_employees ?? 0}
          subtitle={`${summary.active_employees ?? 0} active staff`}
          icon={UserCheck}
        />
      </div>

      {/* Operational Status Row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard
          title="Pending Tasks"
          value={summary.pending_tasks ?? 0}
          subtitle={`${summary.in_progress_tasks ?? 0} in progress`}
          icon={CheckSquare}
        />
        <StatCard
          title="Completed Tasks"
          value={summary.completed_tasks ?? 0}
          subtitle="Finished operational items"
          icon={CheckSquare}
        />
        <StatCard
          title="Pending Approvals"
          value={summary.pending_approvals ?? 0}
          subtitle={`${summary.low_stock_products_count ?? 0} low-stock products`}
          icon={ShieldCheck}
          accent={(summary.pending_approvals ?? 0) > 0}
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle subtitle="Monthly non-cancelled revenue over the last 12 months">
              Monthly Revenue Trend
            </CardTitle>
          </CardHeader>
          <CardContent>
            {data?.monthly_revenue_chart?.length ? (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.monthly_revenue_chart}>
                    <CartesianGrid stroke="#27272a" strokeDasharray="3 3" />
                    <XAxis dataKey="month" stroke="#a1a1aa" fontSize={12} />
                    <YAxis stroke="#a1a1aa" fontSize={12} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#111114",
                        borderColor: "#27272a",
                        borderRadius: "0.5rem",
                        color: "#f4f4f5",
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="revenue"
                      stroke="#ef4444"
                      fill="#dc2626"
                      fillOpacity={0.18}
                      strokeWidth={2}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="py-16 text-center text-sm text-zinc-500">
                No monthly sales data recorded yet.
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle subtitle="Daily sales performance over the last 14 days">
              Daily Sales Performance
            </CardTitle>
          </CardHeader>
          <CardContent>
            {data?.sales_performance_chart?.length ? (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.sales_performance_chart}>
                    <CartesianGrid stroke="#27272a" strokeDasharray="3 3" />
                    <XAxis dataKey="date" stroke="#a1a1aa" fontSize={12} />
                    <YAxis stroke="#a1a1aa" fontSize={12} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#111114",
                        borderColor: "#27272a",
                        borderRadius: "0.5rem",
                        color: "#f4f4f5",
                      }}
                    />
                    <Bar dataKey="revenue" fill="#dc2626" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="py-16 text-center text-sm text-zinc-500">
                No recent sales recorded in the last 14 days.
              </p>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Top Products & Low Stock */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle subtitle="Highest revenue-generating products">
              Top Performing Products
            </CardTitle>
            <Link to="/products" className="text-xs text-red-400 hover:text-red-300">
              View catalog
            </Link>
          </CardHeader>
          <DataTable
            keyField="product_id"
            data={data?.top_products || []}
            emptyMessage="No product sales recorded yet."
            columns={[
              { key: "sku", label: "SKU" },
              { key: "name", label: "Product" },
              { key: "units_sold", label: "Units" },
              {
                key: "total_revenue",
                label: "Revenue",
                render: (row) => formatCurrency(row.total_revenue),
              },
            ]}
          />
        </Card>

        <Card>
          <CardHeader>
            <CardTitle subtitle="Active products at or below low-stock threshold">
              Low Stock Alerts
            </CardTitle>
            <AlertTriangle className="h-4 w-4 text-amber-400" />
          </CardHeader>
          <DataTable
            data={data?.low_stock_products || []}
            emptyMessage="All active products are sufficiently stocked."
            columns={[
              { key: "sku", label: "SKU" },
              { key: "name", label: "Product" },
              {
                key: "stock_quantity",
                label: "Stock",
                render: (row) => (
                  <Badge tone="danger">{row.stock_quantity} left</Badge>
                ),
              },
              { key: "low_stock_threshold", label: "Threshold" },
            ]}
          />
        </Card>
      </div>

      {/* Recent Transactions & Recent Activities */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle subtitle="Latest recorded sales transactions">
              Recent Transactions
            </CardTitle>
            <Link to="/sales" className="text-xs text-red-400 hover:text-red-300">
              View all sales
            </Link>
          </CardHeader>
          <DataTable
            data={data?.recent_transactions || []}
            emptyMessage="No transactions recorded yet."
            columns={[
              { key: "invoice_number", label: "Invoice" },
              { key: "customer_name", label: "Customer" },
              {
                key: "total_amount",
                label: "Total",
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

        <Card>
          <CardHeader>
            <CardTitle subtitle="Latest AI agent and user audit events">
              Recent Activity Feed
            </CardTitle>
            <Link to="/activity-logs" className="text-xs text-red-400 hover:text-red-300">
              Full audit log
            </Link>
          </CardHeader>
          <DataTable
            data={data?.recent_activities || []}
            emptyMessage="No activity logs yet."
            columns={[
              {
                key: "actor_type",
                label: "Actor",
                render: (row) => (
                  <span className="text-xs text-zinc-300">
                    {row.username || row.actor_type}
                  </span>
                ),
              },
              { key: "action", label: "Action" },
              {
                key: "status",
                label: "Status",
                render: (row) => <Badge>{row.status}</Badge>,
              },
              {
                key: "created_at",
                label: "Time",
                render: (row) => (
                  <span className="text-xs text-zinc-400">
                    {formatDateTime(row.created_at)}
                  </span>
                ),
              },
            ]}
          />
        </Card>
      </div>
    </div>
  );
}
