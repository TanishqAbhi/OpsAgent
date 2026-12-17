import { useEffect, useState } from "react";
import { Check, Eye, Plus, ShieldCheck, X } from "lucide-react";
import { approvalsApi } from "../api/services";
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
import { formatDateTime } from "../utils/formatters";

export function ApprovalsPage() {
  const { isAdmin } = useAuth();

  const [approvals, setApprovals] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Admin review modal
  const [reviewModal, setReviewModal] = useState({
    open: false,
    item: null,
    notes: "",
    submitting: false,
  });

  // New approval request modal
  const [createOpen, setCreateOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [newForm, setNewForm] = useState({
    action_type: "create_task",
    title: "",
    description: "",
    task_title: "",
    task_priority: "medium",
    notif_title: "",
    notif_message: "",
  });

  const loadApprovals = async (targetPage = page) => {
    setLoading(true);
    setError("");
    try {
      const params = { page: targetPage };
      if (statusFilter) params.status = statusFilter;
      const res = await approvalsApi.list(params);
      setApprovals(res.data?.results || []);
      setTotalCount(res.data?.count || 0);
    } catch (err) {
      setError(extractApiError(err, "Failed to load approval requests."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadApprovals(page);
  }, [page, statusFilter]);

  const handleDecision = async (decision) => {
    if (!reviewModal.item) return;
    setReviewModal((prev) => ({ ...prev, submitting: true }));
    setError("");
    setSuccess("");
    try {
      if (decision === "approve") {
        await approvalsApi.approve(reviewModal.item.id, reviewModal.notes);
        setSuccess(`Approval request #${reviewModal.item.id} approved and executed.`);
      } else {
        await approvalsApi.reject(reviewModal.item.id, reviewModal.notes);
        setSuccess(`Approval request #${reviewModal.item.id} rejected.`);
      }
      setReviewModal({ open: false, item: null, notes: "", submitting: false });
      loadApprovals(page);
    } catch (err) {
      setError(extractApiError(err, "Could not process approval decision."));
      setReviewModal((prev) => ({ ...prev, submitting: false }));
    }
  };

  const handleCreateRequest = async (e) => {
    e.preventDefault();
    setCreating(true);
    setError("");
    setSuccess("");
    try {
      const payload =
        newForm.action_type === "create_task"
          ? {
              title: newForm.task_title || newForm.title,
              description: newForm.description,
              priority: newForm.task_priority,
            }
          : {
              title: newForm.notif_title || newForm.title,
              message: newForm.notif_message || newForm.description,
            };

      await approvalsApi.create({
        action_type: newForm.action_type,
        title: newForm.title,
        description: newForm.description,
        payload,
      });
      setSuccess("Approval request submitted for admin review.");
      setCreateOpen(false);
      setNewForm({
        action_type: "create_task",
        title: "",
        description: "",
        task_title: "",
        task_priority: "medium",
        notif_title: "",
        notif_message: "",
      });
      loadApprovals(1);
    } catch (err) {
      setError(extractApiError(err, "Failed to submit approval request."));
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Human Approval Requests"
        description={
          isAdmin
            ? "Review, confirm, or reject sensitive business operations proposed by AI or team members."
            : "Track approval requests you submitted and request new operations."
        }
        actions={
          <Button onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" />
            New Request
          </Button>
        }
      />

      {error && <ErrorAlert message={error} onDismiss={() => setError("")} />}
      {success && <SuccessAlert message={success} onDismiss={() => setSuccess("")} />}

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-800/80 p-4">
          <div className="flex items-center gap-2 text-xs text-zinc-400">
            <ShieldCheck className="h-4 w-4 text-red-400" />
            <span>Sensitive actions require explicit Admin confirmation before execution.</span>
          </div>
          <select
            value={statusFilter}
            onChange={(e) => {
              setPage(1);
              setStatusFilter(e.target.value);
            }}
            className="rounded-lg border border-zinc-800 bg-[#09090b] px-3 py-2 text-sm text-zinc-200 focus:outline-none"
          >
            <option value="">All States</option>
            <option value="pending">Pending</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
            <option value="failed">Failed</option>
          </select>
        </div>

        {loading ? (
          <LoadingState message="Loading approval queue..." />
        ) : (
          <>
            <DataTable
              data={approvals}
              emptyMessage="No approval requests found."
              columns={[
                { key: "id", label: "ID", render: (row) => `#${row.id}` },
                {
                  key: "title",
                  label: "Proposed Action",
                  render: (row) => (
                    <div>
                      <p className="font-medium text-zinc-100">{row.title}</p>
                      <p className="text-xs text-zinc-400">
                        {row.action_type.replace(/_/g, " ")}
                      </p>
                    </div>
                  ),
                },
                {
                  key: "requested_by_username",
                  label: "Requested By",
                  render: (row) => row.requested_by_username || "—",
                },
                {
                  key: "status",
                  label: "Status",
                  render: (row) => <Badge>{row.status}</Badge>,
                },
                {
                  key: "reviewed_by_username",
                  label: "Reviewed By",
                  render: (row) => row.reviewed_by_username || "—",
                },
                {
                  key: "created_at",
                  label: "Created",
                  render: (row) => (
                    <span className="text-xs text-zinc-400">
                      {formatDateTime(row.created_at)}
                    </span>
                  ),
                },
                {
                  key: "actions",
                  label: "Action",
                  render: (row) => (
                    <Button
                      size="sm"
                      variant={isAdmin && row.status === "pending" ? "primary" : "secondary"}
                      onClick={() =>
                        setReviewModal({
                          open: true,
                          item: row,
                          notes: "",
                          submitting: false,
                        })
                      }
                    >
                      <Eye className="h-3.5 w-3.5" />
                      {isAdmin && row.status === "pending" ? "Review" : "Details"}
                    </Button>
                  ),
                },
              ]}
            />
            <Pagination page={page} totalCount={totalCount} onPageChange={setPage} />
          </>
        )}
      </Card>

      <Modal
        open={reviewModal.open}
        onClose={() =>
          setReviewModal({ open: false, item: null, notes: "", submitting: false })
        }
        title={reviewModal.item?.title || "Approval Request"}
        subtitle={`Action: ${reviewModal.item?.action_type?.replace(/_/g, " ") || ""}`}
        maxWidth="max-w-xl"
      >
        {reviewModal.item && (
          <div className="space-y-4 text-sm">
            <div className="flex items-center justify-between rounded-lg border border-zinc-800 bg-[#09090b] px-4 py-2.5 text-xs">
              <span className="text-zinc-400">
                Requested by:{" "}
                <strong className="text-zinc-200">
                  {reviewModal.item.requested_by_username || "System"}
                </strong>
              </span>
              <Badge>{reviewModal.item.status}</Badge>
            </div>

            {reviewModal.item.description && (
              <p className="text-xs text-zinc-300">{reviewModal.item.description}</p>
            )}

            <div>
              <p className="mb-1.5 text-xs font-medium text-zinc-400">
                Proposed Action Payload
              </p>
              <pre className="overflow-x-auto rounded-lg border border-zinc-800 bg-[#09090b] p-3 text-xs text-zinc-200">
                {JSON.stringify(reviewModal.item.payload, null, 2)}
              </pre>
            </div>

            {reviewModal.item.execution_result &&
              Object.keys(reviewModal.item.execution_result).length > 0 && (
                <div>
                  <p className="mb-1.5 text-xs font-medium text-zinc-400">
                    Execution Outcome
                  </p>
                  <pre className="overflow-x-auto rounded-lg border border-zinc-800 bg-[#09090b] p-3 text-xs text-emerald-300">
                    {JSON.stringify(reviewModal.item.execution_result, null, 2)}
                  </pre>
                </div>
              )}

            {isAdmin && reviewModal.item.status === "pending" && (
              <>
                <Textarea
                  label="Review Notes (Optional)"
                  rows={2}
                  value={reviewModal.notes}
                  onChange={(e) =>
                    setReviewModal((prev) => ({ ...prev, notes: e.target.value }))
                  }
                />
                <div className="flex justify-end gap-2 pt-2">
                  <Button
                    variant="danger"
                    disabled={reviewModal.submitting}
                    onClick={() => handleDecision("reject")}
                  >
                    <X className="h-4 w-4" />
                    Reject
                  </Button>
                  <Button
                    disabled={reviewModal.submitting}
                    onClick={() => handleDecision("approve")}
                  >
                    <Check className="h-4 w-4" />
                    Approve & Execute
                  </Button>
                </div>
              </>
            )}
          </div>
        )}
      </Modal>

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Submit Approval Request"
      >
        <form onSubmit={handleCreateRequest} className="space-y-4">
          <Select
            label="Action Type"
            value={newForm.action_type}
            onChange={(e) =>
              setNewForm({ ...newForm, action_type: e.target.value })
            }
          >
            <option value="create_task">Create Task</option>
            <option value="send_notification">Send Notification</option>
          </Select>
          <Input
            label="Request Title *"
            value={newForm.title}
            onChange={(e) => setNewForm({ ...newForm, title: e.target.value })}
            required
          />
          {newForm.action_type === "create_task" ? (
            <>
              <Input
                label="Task Title *"
                value={newForm.task_title}
                onChange={(e) =>
                  setNewForm({ ...newForm, task_title: e.target.value })
                }
                required
              />
              <Select
                label="Task Priority"
                value={newForm.task_priority}
                onChange={(e) =>
                  setNewForm({ ...newForm, task_priority: e.target.value })
                }
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </Select>
            </>
          ) : (
            <>
              <Input
                label="Notification Title *"
                value={newForm.notif_title}
                onChange={(e) =>
                  setNewForm({ ...newForm, notif_title: e.target.value })
                }
                required
              />
              <Textarea
                label="Notification Message *"
                rows={2}
                value={newForm.notif_message}
                onChange={(e) =>
                  setNewForm({ ...newForm, notif_message: e.target.value })
                }
                required
              />
            </>
          )}
          <Textarea
            label="Description / Reason"
            rows={2}
            value={newForm.description}
            onChange={(e) =>
              setNewForm({ ...newForm, description: e.target.value })
            }
          />
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={creating}>
              {creating ? "Submitting..." : "Submit for Approval"}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
