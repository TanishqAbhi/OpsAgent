import { useEffect, useState } from "react";
import { Pencil, Plus, Search, Trash2 } from "lucide-react";
import { customersApi, employeesApi, tasksApi } from "../api/services";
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
import { formatDate } from "../utils/formatters";

const EMPTY_FORM = {
  title: "",
  description: "",
  status: "pending",
  priority: "medium",
  due_date: "",
  assigned_to: "",
  customer: "",
};

export function TasksPage() {
  const { isAdmin } = useAuth();

  const [tasks, setTasks] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const [customers, setCustomers] = useState([]);
  const [employees, setEmployees] = useState([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);

  const loadTasks = async (targetPage = page) => {
    setLoading(true);
    setError("");
    try {
      const params = { page: targetPage };
      if (search.trim()) params.search = search.trim();
      if (statusFilter) params.status = statusFilter;

      const res = await tasksApi.list(params);
      setTasks(res.data?.results || []);
      setTotalCount(res.data?.count || 0);
    } catch (err) {
      setError(extractApiError(err, "Failed to load tasks."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTasks(page);
  }, [page, statusFilter]);

  const loadOptions = async () => {
    try {
      const [custRes, empRes] = await Promise.all([
        customersApi.list({ page: 1 }),
        employeesApi.list({ page: 1 }),
      ]);
      setCustomers(custRes.data?.results || []);
      setEmployees(empRes.data?.results || []);
    } catch {
      // Optional dropdown lists
    }
  };

  const openCreate = () => {
    loadOptions();
    setEditing(null);
    setForm(EMPTY_FORM);
    setModalOpen(true);
  };

  const openEdit = (task) => {
    loadOptions();
    setEditing(task);
    setForm({
      title: task.title || "",
      description: task.description || "",
      status: task.status || "pending",
      priority: task.priority || "medium",
      due_date: task.due_date ? task.due_date.slice(0, 16) : "",
      assigned_to: task.assigned_to ? String(task.assigned_to) : "",
      customer: task.customer ? String(task.customer) : "",
    });
    setModalOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const payload = {
        title: form.title,
        description: form.description,
        status: form.status,
        priority: form.priority,
        due_date: form.due_date ? new Date(form.due_date).toISOString() : null,
        customer: form.customer ? Number(form.customer) : null,
      };
      if (isAdmin || !editing) {
        if (form.assigned_to) payload.assigned_to = Number(form.assigned_to);
        else if (isAdmin) payload.assigned_to = null;
      }

      if (editing) {
        await tasksApi.update(editing.id, payload);
        setSuccess("Task updated.");
      } else {
        await tasksApi.create(payload);
        setSuccess("Task created.");
      }
      setModalOpen(false);
      loadTasks(page);
    } catch (err) {
      setError(extractApiError(err, "Failed to save task."));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (task) => {
    if (!window.confirm(`Delete task "${task.title}"?`)) return;
    setError("");
    setSuccess("");
    try {
      await tasksApi.remove(task.id);
      setSuccess("Task deleted.");
      loadTasks(page);
    } catch (err) {
      setError(extractApiError(err, "Failed to delete task."));
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Tasks"
        description={
          isAdmin
            ? "Manage and assign operational tasks across all employees."
            : "View and update tasks assigned to you."
        }
        actions={
          <Button onClick={openCreate}>
            <Plus className="h-4 w-4" />
            New Task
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
              loadTasks(1);
            }}
            className="flex flex-1 items-center gap-2"
          >
            <div className="relative min-w-[200px] flex-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-500" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search tasks, customer, assignee..."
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
            <option value="pending">Pending</option>
            <option value="in_progress">In Progress</option>
            <option value="completed">Completed</option>
            <option value="cancelled">Cancelled</option>
          </select>
        </div>

        {loading ? (
          <LoadingState message="Loading tasks..." />
        ) : (
          <>
            <DataTable
              data={tasks}
              emptyMessage="No tasks found."
              columns={[
                {
                  key: "title",
                  label: "Task",
                  render: (row) => (
                    <div>
                      <p className="font-medium text-zinc-100">{row.title}</p>
                      {row.customer_name && (
                        <p className="text-xs text-zinc-400">
                          Customer: {row.customer_name}
                        </p>
                      )}
                    </div>
                  ),
                },
                {
                  key: "assigned_to_name",
                  label: "Assigned To",
                  render: (row) => row.assigned_to_name || "Unassigned",
                },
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
                  label: "Due Date",
                  render: (row) => formatDate(row.due_date),
                },
                {
                  key: "actions",
                  label: "Actions",
                  render: (row) => (
                    <div className="flex items-center gap-1.5">
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => openEdit(row)}
                      >
                        <Pencil className="h-3.5 w-3.5" />
                      </Button>
                      {isAdmin && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleDelete(row)}
                        >
                          <Trash2 className="h-3.5 w-3.5 text-red-400" />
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
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? "Update Task" : "Create Task"}
      >
        <form onSubmit={handleSave} className="space-y-4">
          <Input
            label="Title *"
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            required
          />
          <Textarea
            label="Description"
            rows={3}
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
          />
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Select
              label="Status"
              value={form.status}
              onChange={(e) => setForm({ ...form, status: e.target.value })}
            >
              <option value="pending">Pending</option>
              <option value="in_progress">In Progress</option>
              <option value="completed">Completed</option>
              <option value="cancelled">Cancelled</option>
            </Select>
            <Select
              label="Priority"
              value={form.priority}
              onChange={(e) => setForm({ ...form, priority: e.target.value })}
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="urgent">Urgent</option>
            </Select>
            <Input
              label="Due Date"
              type="datetime-local"
              value={form.due_date}
              onChange={(e) => setForm({ ...form, due_date: e.target.value })}
            />
            <Select
              label="Customer (Optional)"
              value={form.customer}
              onChange={(e) => setForm({ ...form, customer: e.target.value })}
            >
              <option value="">None</option>
              {customers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </Select>
          </div>

          {isAdmin && (
            <Select
              label="Assign To Employee"
              value={form.assigned_to}
              onChange={(e) => setForm({ ...form, assigned_to: e.target.value })}
            >
              <option value="">Unassigned</option>
              {employees.map((emp) => (
                <option key={emp.id} value={emp.id}>
                  {emp.full_name} ({emp.department})
                </option>
              ))}
            </Select>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? "Saving..." : editing ? "Save Changes" : "Create Task"}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
