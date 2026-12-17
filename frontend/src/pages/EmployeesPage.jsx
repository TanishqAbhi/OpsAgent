import { useEffect, useState } from "react";
import { BarChart3, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { employeesApi } from "../api/services";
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
} from "../components/ui";
import { formatCurrency } from "../utils/formatters";

const EMPTY_FORM = {
  employee_code: "",
  full_name: "",
  email: "",
  phone: "",
  department: "",
  position: "",
  status: "active",
  monthly_sales_target: "0.00",
};

export function EmployeesPage() {
  const { isAdmin } = useAuth();

  const [employees, setEmployees] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);

  const [perfModal, setPerfModal] = useState({ open: false, data: null, loading: false });

  const loadEmployees = async (targetPage = page) => {
    setLoading(true);
    setError("");
    try {
      const params = { page: targetPage };
      if (search.trim()) params.search = search.trim();
      if (statusFilter) params.status = statusFilter;

      const res = await employeesApi.list(params);
      setEmployees(res.data?.results || []);
      setTotalCount(res.data?.count || 0);
    } catch (err) {
      setError(extractApiError(err, "Failed to load employees."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadEmployees(page);
  }, [page, statusFilter]);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      if (editing) {
        await employeesApi.update(editing.id, form);
        setSuccess("Employee updated.");
      } else {
        await employeesApi.create(form);
        setSuccess("Employee created.");
      }
      setModalOpen(false);
      loadEmployees(page);
    } catch (err) {
      setError(extractApiError(err, "Failed to save employee."));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (emp) => {
    if (!window.confirm(`Delete employee "${emp.full_name}"?`)) return;
    setError("");
    setSuccess("");
    try {
      await employeesApi.remove(emp.id);
      setSuccess("Employee deleted.");
      loadEmployees(page);
    } catch (err) {
      setError(extractApiError(err, "Failed to delete employee."));
    }
  };

  const openPerformance = async (emp) => {
    setPerfModal({ open: true, data: null, loading: true });
    try {
      const res = await employeesApi.performance(emp.id);
      setPerfModal({ open: true, data: res.data, loading: false });
    } catch (err) {
      setPerfModal({ open: false, data: null, loading: false });
      setError(extractApiError(err, "Failed to load employee performance."));
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Employees"
        description="View team directory, sales targets, and individual revenue performance."
        actions={
          isAdmin && (
            <Button
              onClick={() => {
                setEditing(null);
                setForm(EMPTY_FORM);
                setModalOpen(true);
              }}
            >
              <Plus className="h-4 w-4" />
              Add Employee
            </Button>
          )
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
              loadEmployees(1);
            }}
            className="flex flex-1 items-center gap-2"
          >
            <div className="relative min-w-[200px] flex-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-500" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search code, name, department..."
                className="w-full rounded-lg border border-zinc-800 bg-[#09090b] py-2 pl-9 pr-3 text-sm text-zinc-100 placeholder-zinc-500 focus:border-red-500/60 focus:outline-none"
              />
            </div>
            <Button type="submit" variant="secondary">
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
            <option value="on_leave">On Leave</option>
            <option value="inactive">Inactive</option>
          </select>
        </div>

        {loading ? (
          <LoadingState message="Loading employees..." />
        ) : (
          <>
            <DataTable
              data={employees}
              emptyMessage="No employees found."
              columns={[
                { key: "employee_code", label: "Code" },
                {
                  key: "full_name",
                  label: "Employee",
                  render: (row) => (
                    <div>
                      <p className="font-medium text-zinc-100">{row.full_name}</p>
                      <p className="text-xs text-zinc-400">{row.email}</p>
                    </div>
                  ),
                },
                {
                  key: "department",
                  label: "Role",
                  render: (row) => (
                    <div>
                      <p className="text-zinc-200">{row.position}</p>
                      <p className="text-xs text-zinc-400">{row.department}</p>
                    </div>
                  ),
                },
                {
                  key: "status",
                  label: "Status",
                  render: (row) => <Badge>{row.status.replace("_", " ")}</Badge>,
                },
                { key: "total_sales_count", label: "Sales" },
                {
                  key: "total_revenue",
                  label: "Revenue",
                  render: (row) => formatCurrency(row.total_revenue),
                },
                {
                  key: "actions",
                  label: "Actions",
                  render: (row) => (
                    <div className="flex items-center gap-1.5">
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => openPerformance(row)}
                        title="Performance"
                      >
                        <BarChart3 className="h-3.5 w-3.5" />
                      </Button>
                      {isAdmin && (
                        <>
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => {
                              setEditing(row);
                              setForm({
                                employee_code: row.employee_code,
                                full_name: row.full_name,
                                email: row.email,
                                phone: row.phone || "",
                                department: row.department,
                                position: row.position,
                                status: row.status,
                                monthly_sales_target: row.monthly_sales_target,
                              });
                              setModalOpen(true);
                            }}
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => handleDelete(row)}
                          >
                            <Trash2 className="h-3.5 w-3.5 text-red-400" />
                          </Button>
                        </>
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
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? "Edit Employee" : "Add Employee"}
      >
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Input
              label="Employee Code *"
              placeholder="EMP-001"
              value={form.employee_code}
              onChange={(e) => setForm({ ...form, employee_code: e.target.value })}
              required
            />
            <Input
              label="Full Name *"
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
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
              label="Department *"
              value={form.department}
              onChange={(e) => setForm({ ...form, department: e.target.value })}
              required
            />
            <Input
              label="Position *"
              value={form.position}
              onChange={(e) => setForm({ ...form, position: e.target.value })}
              required
            />
            <Select
              label="Status"
              value={form.status}
              onChange={(e) => setForm({ ...form, status: e.target.value })}
            >
              <option value="active">Active</option>
              <option value="on_leave">On Leave</option>
              <option value="inactive">Inactive</option>
            </Select>
            <Input
              label="Monthly Sales Target"
              type="number"
              step="0.01"
              min="0"
              value={form.monthly_sales_target}
              onChange={(e) =>
                setForm({ ...form, monthly_sales_target: e.target.value })
              }
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? "Saving..." : editing ? "Save Changes" : "Create Employee"}
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={perfModal.open}
        onClose={() => setPerfModal({ open: false, data: null, loading: false })}
        title="Employee Performance"
      >
        {perfModal.loading ? (
          <LoadingState />
        ) : perfModal.data ? (
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div className="rounded-lg border border-zinc-800 bg-[#09090b] p-3">
              <p className="text-xs text-zinc-400">Employee</p>
              <p className="mt-1 font-medium text-zinc-100">
                {perfModal.data.full_name}
              </p>
            </div>
            <div className="rounded-lg border border-zinc-800 bg-[#09090b] p-3">
              <p className="text-xs text-zinc-400">Completed Sales</p>
              <p className="mt-1 font-semibold text-zinc-100">
                {perfModal.data.total_sales}
              </p>
            </div>
            <div className="rounded-lg border border-zinc-800 bg-[#09090b] p-3">
              <p className="text-xs text-zinc-400">Total Revenue</p>
              <p className="mt-1 font-semibold text-zinc-100">
                {formatCurrency(perfModal.data.total_revenue)}
              </p>
            </div>
            <div className="rounded-lg border border-zinc-800 bg-[#09090b] p-3">
              <p className="text-xs text-zinc-400">Target Attainment</p>
              <p className="mt-1 font-semibold text-red-400">
                {perfModal.data.target_attainment_percent}%
              </p>
            </div>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
