import { useEffect, useState } from "react";
import { Ban, CreditCard, Plus, Search, ShoppingCart, Trash2 } from "lucide-react";
import { customersApi, employeesApi, productsApi, salesApi } from "../api/services";
import { extractApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import {
  Badge,
  Button,
  Card,
  DataTable,
  ErrorAlert,
  Input,
  LoadingState,
  Modal,
  PageHeader,
  Pagination,
  Select,
  StatCard,
  SuccessAlert,
  Textarea,
} from "../components/ui";
import { formatCurrency, formatDateTime } from "../utils/formatters";

export function SalesPage() {
  const { isAdmin } = useAuth();

  const [sales, setSales] = useState([]);
  const [summary, setSummary] = useState(null);
  const [totalCount, setTotalCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [paymentFilter, setPaymentFilter] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Create Sale modal state
  const [createOpen, setCreateOpen] = useState(false);
  const [customers, setCustomers] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [products, setProducts] = useState([]);
  const [saleForm, setSaleForm] = useState({
    customer: "",
    employee: "",
    paid_amount: "0.00",
    notes: "",
    items: [{ product: "", quantity: 1 }],
  });
  const [saving, setSaving] = useState(false);

  // Payment modal state
  const [paymentModal, setPaymentModal] = useState({ open: false, sale: null, amount: "" });

  const loadSales = async (targetPage = page) => {
    setLoading(true);
    setError("");
    try {
      const params = { page: targetPage };
      if (search.trim()) params.search = search.trim();
      if (paymentFilter) params.payment_status = paymentFilter;

      const [listRes, summaryRes] = await Promise.all([
        salesApi.list(params),
        salesApi.summary(),
      ]);
      setSales(listRes.data?.results || []);
      setTotalCount(listRes.data?.count || 0);
      setSummary(summaryRes.data);
    } catch (err) {
      setError(extractApiError(err, "Failed to load sales records."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSales(page);
  }, [page, paymentFilter]);

  const openCreateModal = async () => {
    setError("");
    try {
      const [custRes, empRes, prodRes] = await Promise.all([
        customersApi.list({ page: 1 }),
        employeesApi.list({ page: 1 }),
        productsApi.list({ is_active: "true", page: 1 }),
      ]);
      const custList = custRes.data?.results || [];
      const empList = empRes.data?.results || [];
      const prodList = prodRes.data?.results || [];
      setCustomers(custList);
      setEmployees(empList);
      setProducts(prodList);
      setSaleForm({
        customer: custList[0]?.id ? String(custList[0].id) : "",
        employee: empList[0]?.id ? String(empList[0].id) : "",
        paid_amount: "0.00",
        notes: "",
        items: [{ product: prodList[0]?.id ? String(prodList[0].id) : "", quantity: 1 }],
      });
      setCreateOpen(true);
    } catch (err) {
      setError(extractApiError(err, "Failed to load options for creating a sale."));
    }
  };

  const estimatedTotal = saleForm.items.reduce((sum, item) => {
    const prod = products.find((p) => String(p.id) === String(item.product));
    if (!prod) return sum;
    return sum + Number(prod.unit_price) * Number(item.quantity || 0);
  }, 0);

  const handleCreateSale = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const payload = {
        customer: Number(saleForm.customer),
        employee: saleForm.employee ? Number(saleForm.employee) : null,
        paid_amount: saleForm.paid_amount || "0.00",
        notes: saleForm.notes,
        items: saleForm.items.map((i) => ({
          product: Number(i.product),
          quantity: Number(i.quantity),
        })),
      };
      await salesApi.create(payload);
      setSuccess("Sale recorded and inventory updated.");
      setCreateOpen(false);
      loadSales(1);
    } catch (err) {
      setError(extractApiError(err, "Failed to record sale."));
    } finally {
      setSaving(false);
    }
  };

  const handleRecordPayment = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    try {
      await salesApi.recordPayment(paymentModal.sale.id, paymentModal.amount);
      setSuccess(`Payment recorded for ${paymentModal.sale.invoice_number}.`);
      setPaymentModal({ open: false, sale: null, amount: "" });
      loadSales(page);
    } catch (err) {
      setError(extractApiError(err, "Failed to record payment."));
    }
  };

  const handleCancelSale = async (sale) => {
    if (!window.confirm(`Cancel invoice ${sale.invoice_number} and restore stock?`)) return;
    setError("");
    setSuccess("");
    try {
      await salesApi.cancel(sale.id);
      setSuccess(`Invoice ${sale.invoice_number} cancelled and stock restored.`);
      loadSales(page);
    } catch (err) {
      setError(extractApiError(err, "Failed to cancel sale."));
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Sales & Transactions"
        description="Record multi-item invoices, track payment collections, and manage order status."
        actions={
          <Button onClick={openCreateModal}>
            <Plus className="h-4 w-4" />
            Record Sale
          </Button>
        }
      />

      {error && <ErrorAlert message={error} onDismiss={() => setError("")} />}
      {success && <SuccessAlert message={success} onDismiss={() => setSuccess("")} />}

      {summary && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard
            title="Total Revenue"
            value={formatCurrency(summary.total_revenue)}
            subtitle={`${summary.total_orders} orders`}
            icon={ShoppingCart}
            accent
          />
          <StatCard
            title="Total Collected"
            value={formatCurrency(summary.total_collected)}
          />
          <StatCard
            title="Pending Payments"
            value={formatCurrency(summary.total_pending)}
          />
          <StatCard
            title="This Month Revenue"
            value={formatCurrency(summary.current_month_revenue)}
            subtitle={`${summary.current_month_orders} orders this month`}
          />
        </div>
      )}

      <Card>
        <div className="flex flex-wrap items-center gap-3 border-b border-zinc-800/80 p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setPage(1);
              loadSales(1);
            }}
            className="flex flex-1 items-center gap-2"
          >
            <div className="relative min-w-[200px] flex-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-500" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search invoice, customer, employee..."
                className="w-full rounded-lg border border-zinc-800 bg-[#09090b] py-2 pl-9 pr-3 text-sm text-zinc-100 placeholder-zinc-500 focus:border-red-500/60 focus:outline-none"
              />
            </div>
            <Button type="submit" variant="secondary">
              Search
            </Button>
          </form>

          <select
            value={paymentFilter}
            onChange={(e) => {
              setPage(1);
              setPaymentFilter(e.target.value);
            }}
            className="rounded-lg border border-zinc-800 bg-[#09090b] px-3 py-2 text-sm text-zinc-200 focus:outline-none"
          >
            <option value="">All Payment Statuses</option>
            <option value="paid">Paid</option>
            <option value="partial">Partial</option>
            <option value="pending">Pending</option>
          </select>
        </div>

        {loading ? (
          <LoadingState message="Loading sales..." />
        ) : (
          <>
            <DataTable
              data={sales}
              emptyMessage="No sales recorded yet."
              columns={[
                { key: "invoice_number", label: "Invoice" },
                { key: "customer_name", label: "Customer" },
                {
                  key: "sale_date",
                  label: "Date",
                  render: (row) => (
                    <span className="text-xs text-zinc-400">
                      {formatDateTime(row.sale_date)}
                    </span>
                  ),
                },
                {
                  key: "total_amount",
                  label: "Total",
                  render: (row) => formatCurrency(row.total_amount),
                },
                {
                  key: "pending_amount",
                  label: "Pending",
                  render: (row) => formatCurrency(row.pending_amount),
                },
                {
                  key: "payment_status",
                  label: "Payment",
                  render: (row) => <Badge>{row.payment_status}</Badge>,
                },
                {
                  key: "status",
                  label: "Order",
                  render: (row) => <Badge>{row.status}</Badge>,
                },
                {
                  key: "actions",
                  label: "Actions",
                  render: (row) => (
                    <div className="flex items-center gap-1.5">
                      {row.status !== "cancelled" &&
                        Number(row.pending_amount) > 0 && (
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() =>
                              setPaymentModal({
                                open: true,
                                sale: row,
                                amount: row.pending_amount,
                              })
                            }
                            title="Record Payment"
                          >
                            <CreditCard className="h-3.5 w-3.5" />
                            Pay
                          </Button>
                        )}
                      {isAdmin && row.status !== "cancelled" && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleCancelSale(row)}
                          title="Cancel Sale"
                        >
                          <Ban className="h-3.5 w-3.5 text-red-400" />
                        </Button>
                      )}
                    </div>
                  ),
                },
              ]}
            />
            <Pagination page={page} totalCount={totalCount} onPageChange={setPage} />
          </>
        )}
      </Card>

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Record New Sale"
        maxWidth="max-w-2xl"
      >
        <form onSubmit={handleCreateSale} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Select
              label="Customer *"
              value={saleForm.customer}
              onChange={(e) => setSaleForm({ ...saleForm, customer: e.target.value })}
              required
            >
              <option value="">Select customer...</option>
              {customers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.email})
                </option>
              ))}
            </Select>
            <Select
              label="Sales Representative"
              value={saleForm.employee}
              onChange={(e) => setSaleForm({ ...saleForm, employee: e.target.value })}
            >
              <option value="">Unassigned</option>
              {employees.map((emp) => (
                <option key={emp.id} value={emp.id}>
                  {emp.full_name} ({emp.employee_code})
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-2 rounded-lg border border-zinc-800 bg-[#09090b] p-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-zinc-300">Line Items</span>
              <Button
                size="sm"
                variant="secondary"
                onClick={() =>
                  setSaleForm((prev) => ({
                    ...prev,
                    items: [
                      ...prev.items,
                      { product: products[0]?.id ? String(products[0].id) : "", quantity: 1 },
                    ],
                  }))
                }
              >
                <Plus className="h-3.5 w-3.5" />
                Add Item
              </Button>
            </div>
            {saleForm.items.map((item, idx) => (
              <div key={idx} className="flex items-end gap-2">
                <div className="flex-1">
                  <Select
                    label={idx === 0 ? "Product" : undefined}
                    value={item.product}
                    onChange={(e) => {
                      const next = [...saleForm.items];
                      next[idx] = { ...next[idx], product: e.target.value };
                      setSaleForm({ ...saleForm, items: next });
                    }}
                    required
                  >
                    {products.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} — {formatCurrency(p.unit_price)} (Stock: {p.stock_quantity})
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="w-24">
                  <Input
                    label={idx === 0 ? "Qty" : undefined}
                    type="number"
                    min="1"
                    value={item.quantity}
                    onChange={(e) => {
                      const next = [...saleForm.items];
                      next[idx] = { ...next[idx], quantity: e.target.value };
                      setSaleForm({ ...saleForm, items: next });
                    }}
                    required
                  />
                </div>
                {saleForm.items.length > 1 && (
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() =>
                      setSaleForm((prev) => ({
                        ...prev,
                        items: prev.items.filter((_, i) => i !== idx),
                      }))
                    }
                  >
                    <Trash2 className="h-4 w-4 text-red-400" />
                  </Button>
                )}
              </div>
            ))}
            <div className="pt-2 text-right text-sm font-semibold text-zinc-100">
              Estimated Total: {formatCurrency(estimatedTotal)}
            </div>
          </div>

          <Input
            label="Paid Amount"
            type="number"
            step="0.01"
            min="0"
            value={saleForm.paid_amount}
            onChange={(e) => setSaleForm({ ...saleForm, paid_amount: e.target.value })}
          />
          <Textarea
            label="Notes"
            rows={2}
            value={saleForm.notes}
            onChange={(e) => setSaleForm({ ...saleForm, notes: e.target.value })}
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={saving || customers.length === 0 || products.length === 0}
            >
              {saving ? "Recording..." : "Create Sale"}
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={paymentModal.open}
        onClose={() => setPaymentModal({ open: false, sale: null, amount: "" })}
        title={`Record Payment — ${paymentModal.sale?.invoice_number || ""}`}
      >
        <form onSubmit={handleRecordPayment} className="space-y-4">
          <p className="text-xs text-zinc-400">
            Remaining balance:{" "}
            <span className="font-semibold text-zinc-100">
              {formatCurrency(paymentModal.sale?.pending_amount)}
            </span>
          </p>
          <Input
            label="Payment Amount *"
            type="number"
            step="0.01"
            min="0.01"
            value={paymentModal.amount}
            onChange={(e) =>
              setPaymentModal((prev) => ({ ...prev, amount: e.target.value }))
            }
            required
          />
          <div className="flex justify-end gap-2">
            <Button
              variant="secondary"
              onClick={() => setPaymentModal({ open: false, sale: null, amount: "" })}
            >
              Cancel
            </Button>
            <Button type="submit">Submit Payment</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
