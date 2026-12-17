import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Eye, Pencil, Plus, Search, Trash2, Users } from "lucide-react";
import { customersApi } from "../api/services";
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
  SuccessAlert,
  Textarea,
} from "../components/ui";
import { formatCurrency, formatDate } from "../utils/formatters";

const EMPTY_FORM = {
  name: "",
  email: "",
  phone: "",
  company: "",
  address: "",
  status: "active",
  notes: "",
};

export function CustomersPage() {
  const { isAdmin } = useAuth();
  const [searchParams] = useSearchParams();

  const [customers, setCustomers] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState(searchParams.get("search") || "");
  const [statusFilter, setStatusFilter] = useState("");
  const [pendingOnly, setPendingOnly] = useState(false);
  const [inactive60, setInactive60] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editingCustomer, setEditingCustomer] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);

  const [historyModal, setHistoryModal] = useState({ open: false, data: null, loading: false });

  const loadCustomers = async (targetPage = page, searchOverride = search) => {
    setLoading(true);
    setError("");
    try {
      const params = { page: targetPage };
      if (searchOverride.trim()) params.search = searchOverride.trim();
      if (statusFilter) params.status = statusFilter;
      if (pendingOnly) params.has_pending_payment = "true";
      if (inactive60) params.inactive_days = 60;

      const res = await customersApi.list(params);
      setCustomers(res.data?.results || []);
      setTotalCount(res.data?.count || 0);
    } catch (err) {
      setError(extractApiError(err, "Failed to load customers."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const q = searchParams.get("search") || "";
    if (q !== search) {
      setSearch(q);
      setPage(1);
      loadCustomers(1, q);
    }
  }, [searchParams]);

  useEffect(() => {
    loadCustomers(page);
  }, [page, statusFilter, pendingOnly, inactive60]);

  const openCreateModal = () => {
    setEditingCustomer(null);
    setForm(EMPTY_FORM);
    setModalOpen(true);
  };

  const openEditModal = (customer) => {
    setEditingCustomer(customer);
    setForm({
      name: customer.name || "",
      email: customer.email || "",
      phone: customer.phone || "",
      company: customer.company || "",
      address: customer.address || "",
      status: customer.status || "active",
      notes: customer.notes || "",
    });
    setModalOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      if (editingCustomer) {
        await customersApi.update(editingCustomer.id, form);
        setSuccess("Customer updated successfully.");
      } else {
        await customersApi.create(form);
        setSuccess("Customer created successfully.");
      }
      setModalOpen(false);
      loadCustomers(page);
    } catch (err) {
      setError(extractApiError(err, "Failed to save customer."));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (customer) => {
    if (!window.confirm(`Delete customer "${customer.name}"?`)) return;
    setError("");
    setSuccess("");
    try {
      await customersApi.remove(customer.id);
      setSuccess("Customer deleted.");
      loadCustomers(page);
    } catch (err) {
      setError(extractApiError(err, "Cannot delete customer."));
    }
  };

  const openPurchaseHistory = async (customer) => {
    setHistoryModal({ open: true, data: null, loading: true });
    try {
      const res = await customersApi.purchases(customer.id);
      setHistoryModal({ open: true, data: res.data, loading: false });
    } catch (err) {
      setHistoryModal({ open: false, data: null, loading: false });
      setError(extractApiError(err, "Failed to load purchase history."));
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Customers"
        description="Manage customer accounts, purchase totals, and pending balances."
        actions={
          <Button onClick={openCreateModal}>
            <Plus className="h-4 w-4" />
            Add Customer
          </Button>
        }
      />

      {error && <ErrorAlert message={error} onDismiss={() => setError("")} />}
      {success && <SuccessAlert message={success} onDismiss={() => setSuccess("")} />}

      <Card>
        <div className="flex flex-wrap items-center gap-3 border-b border-zinc-800/80 p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setPage(1);
              loadCustomers(1);
            }}
            className="flex flex-1 items-center gap-2"
          >
            <div className="relative min-w-[200px] flex-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-500" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search name, email, company..."
                className="w-full rounded-lg border border-zinc-800 bg-[#09090b] py-2 pl-9 pr-3 text-sm text-zinc-100 placeholder-zinc-500 focus:border-red-500/60 focus:outline-none"
              />
            </div>
            <Button type="submit" variant="secondary" size="md">
              Search
            </Button>
          </form>

          <select
            value={statusFilter}
            onChange={(e) => {
              setPage(1);
              setStatusFilter(e.target.value);
            }}
            className="rounded-lg border border-zinc-800 bg-[#09090b] px-3 py-2 text-sm text-zinc-200 focus:outline-none"
          >
            <option value="">All Statuses</option>
            <option value="active">Active</option>
            <option value="lead">Lead</option>
            <option value="inactive">Inactive</option>
          </select>

          <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-zinc-800 bg-[#09090b] px-3 py-2 text-xs text-zinc-300">
            <input
              type="checkbox"
              checked={pendingOnly}
              onChange={(e) => {
                setPage(1);
                setPendingOnly(e.target.checked);
              }}
              className="accent-red-600"
            />
            Pending Payments
          </label>

          <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-zinc-800 bg-[#09090b] px-3 py-2 text-xs text-zinc-300">
            <input
              type="checkbox"
              checked={inactive60}
              onChange={(e) => {
                setPage(1);
                setInactive60(e.target.checked);
              }}
              className="accent-red-600"
            />
            No Purchase (60d+)
          </label>
        </div>

        {loading ? (
          <LoadingState message="Loading customers..." />
        ) : (
          <>
            <DataTable
              data={customers}
              emptyMessage="No matching customers found."
              columns={[
                {
                  key: "name",
                  label: "Customer",
                  render: (row) => (
                    <div>
                      <p className="font-medium text-zinc-100">{row.name}</p>
                      <p className="text-xs text-zinc-400">{row.email}</p>
                    </div>
                  ),
                },
                { key: "company", label: "Company" },
                {
                  key: "status",
                  label: "Status",
                  render: (row) => <Badge>{row.status}</Badge>,
                },
                { key: "total_purchases", label: "Orders" },
                {
                  key: "total_spent",
                  label: "Total Spent",
                  render: (row) => formatCurrency(row.total_spent),
                },
                {
                  key: "pending_balance",
                  label: "Pending Balance",
                  render: (row) =>
                    Number(row.pending_balance) > 0 ? (
                      <Badge tone="warning">
                        {formatCurrency(row.pending_balance)}
                      </Badge>
                    ) : (
                      <span className="text-zinc-500">$0.00</span>
                    ),
                },
                {
                  key: "actions",
                  label: "Actions",
                  render: (row) => (
                    <div className="flex items-center gap-1.5">
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => openPurchaseHistory(row)}
                        title="Purchase History"
                      >
                        <Eye className="h-3.5 w-3.5" />
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => openEditModal(row)}
                        title="Edit Customer"
                      >
                        <Pencil className="h-3.5 w-3.5" />
                      </Button>
                      {isAdmin && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleDelete(row)}
                          title="Delete Customer"
                        >
                          <Trash2 className="h-3.5 w-3.5 text-red-400" />
                        </Button>
                      )}
                    </div>
                  ),
                },
              ]}
            />
            <Pagination
              page={page}
              totalCount={totalCount}
              onPageChange={setPage}
            />
          </>
        )}
      </Card>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingCustomer ? "Edit Customer" : "Add New Customer"}
      >
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Input
              label="Full Name *"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              required
            />
            <Input
              label="Email *"
              type="email"
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              required
            />
            <Input
              label="Phone"
              value={form.phone}
              onChange={(e) => setForm({ ...form, phone: e.target.value })}
            />
            <Input
              label="Company"
              value={form.company}
              onChange={(e) => setForm({ ...form, company: e.target.value })}
            />
          </div>
          <Select
            label="Status"
            value={form.status}
            onChange={(e) => setForm({ ...form, status: e.target.value })}
          >
            <option value="active">Active</option>
            <option value="lead">Lead</option>
            <option value="inactive">Inactive</option>
          </Select>
          <Textarea
            label="Address"
            rows={2}
            value={form.address}
            onChange={(e) => setForm({ ...form, address: e.target.value })}
          />
          <Textarea
            label="Notes"
            rows={2}
            value={form.notes}
            onChange={(e) => setForm({ ...form, notes: e.target.value })}
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? "Saving..." : editingCustomer ? "Save Changes" : "Create Customer"}
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={historyModal.open}
        onClose={() => setHistoryModal({ open: false, data: null, loading: false })}
        title={
          historyModal.data
            ? `Purchase History — ${historyModal.data.customer_name}`
            : "Purchase History"
        }
        maxWidth="max-w-2xl"
      >
        {historyModal.loading ? (
          <LoadingState message="Loading purchase history..." />
        ) : historyModal.data ? (
          <div className="space-y-4">
            <div className="grid grid-cols-3 gap-3">
              <div className="rounded-lg border border-zinc-800 bg-[#09090b] p-3">
                <p className="text-xs text-zinc-400">Orders</p>
                <p className="mt-1 text-base font-semibold">
                  {historyModal.data.total_purchases}
                </p>
              </div>
              <div className="rounded-lg border border-zinc-800 bg-[#09090b] p-3">
                <p className="text-xs text-zinc-400">Total Spent</p>
                <p className="mt-1 text-base font-semibold">
                  {formatCurrency(historyModal.data.total_spent)}
                </p>
              </div>
              <div className="rounded-lg border border-zinc-800 bg-[#09090b] p-3">
                <p className="text-xs text-zinc-400">Pending Balance</p>
                <p className="mt-1 text-base font-semibold text-amber-300">
                  {formatCurrency(historyModal.data.pending_balance)}
                </p>
              </div>
            </div>

            <DataTable
              data={historyModal.data.purchases || []}
              emptyMessage="This customer has no recorded purchases yet."
              columns={[
                { key: "invoice_number", label: "Invoice" },
                {
                  key: "sale_date",
                  label: "Date",
                  render: (row) => formatDate(row.sale_date),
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
              ]}
            />
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
