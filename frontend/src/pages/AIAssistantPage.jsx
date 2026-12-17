import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bot,
  Database,
  Download,
  Loader2,
  MessageSquarePlus,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
  Wrench,
} from "lucide-react";
import apiClient, { extractApiError } from "../api/client";
import { aiApi } from "../api/services";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorAlert,
  PageHeader,
} from "../components/ui";
import { formatDateTime } from "../utils/formatters";

function StructuredBlock({ data, onError }) {
  if (!data || !data.type) return null;

  const handleReportDownload = async (endpointPath, filename) => {
    try {
      const cleaned = endpointPath.replace(/^\/api/, "");
      const res = await apiClient.get(cleaned, { responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement("a");
      a.href = url;
      a.setAttribute("download", filename);
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      if (onError) {
        onError(extractApiError(err, "Failed to download report."));
      }
    }
  };

  if (data.type === "approval_request" && data.approval) {
    return (
      <div className="mt-3 rounded-lg border border-amber-800/60 bg-amber-950/30 p-3 text-xs">
        <div className="flex items-center justify-between gap-2">
          <span className="flex items-center gap-1.5 font-semibold text-amber-200">
            <ShieldCheck className="h-4 w-4 text-amber-400" />
            Human Approval Required (#{data.approval.approval_request_id})
          </span>
          <Badge tone="warning">Pending Approval</Badge>
        </div>
        <p className="mt-1 text-zinc-300">{data.approval.title}</p>
        <Link
          to="/approvals"
          className="mt-2 inline-block font-medium text-red-400 hover:text-red-300"
        >
          Review in Approvals Queue →
        </Link>
      </div>
    );
  }

  if (data.type === "summary" && data.data) {
    return (
      <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
        {Object.entries(data.data).map(([key, val]) => (
          <div
            key={key}
            className="rounded-lg border border-zinc-800 bg-[#09090b] p-2.5 text-xs"
          >
            <p className="text-[11px] uppercase tracking-wider text-zinc-400">
              {key.replace(/_/g, " ")}
            </p>
            <p className="mt-1 font-semibold text-zinc-100">{String(val)}</p>
          </div>
        ))}
      </div>
    );
  }

  if ((data.type === "table" || data.type === "report") && Array.isArray(data.rows)) {
    const rows = data.rows;
    const cols = rows.length > 0 ? Object.keys(rows[0]) : data.headers || [];
    return (
      <div className="mt-3 space-y-2">
        {data.sql && (
          <pre className="overflow-x-auto rounded-lg border border-zinc-800 bg-[#09090b] p-2.5 text-[11px] text-zinc-300">
            {data.sql}
          </pre>
        )}
        {data.type === "report" && (
          <div className="flex flex-wrap gap-2">
            {data.csv_download_url && (
              <Button
                size="sm"
                variant="outline"
                onClick={() =>
                  handleReportDownload(data.csv_download_url, "ai_report.csv")
                }
              >
                <Download className="h-3.5 w-3.5" />
                Download CSV
              </Button>
            )}
            {data.pdf_download_url && (
              <Button
                size="sm"
                variant="outline"
                onClick={() =>
                  handleReportDownload(data.pdf_download_url, "ai_report.pdf")
                }
              >
                <Download className="h-3.5 w-3.5" />
                Download PDF
              </Button>
            )}
          </div>
        )}
        {rows.length > 0 && (
          <div className="overflow-x-auto rounded-lg border border-zinc-800 bg-[#09090b]">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-zinc-800 text-zinc-400">
                  {cols.map((col) => (
                    <th key={col} className="px-3 py-2 font-medium capitalize">
                      {col.replace(/_/g, " ")}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800/70">
                {rows.slice(0, 15).map((row, i) => (
                  <tr key={i}>
                    {cols.map((col) => (
                      <td key={col} className="px-3 py-2 text-zinc-200">
                        {String(row[col] ?? "—")}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    );
  }

  return null;
}

export function AIAssistantPage() {
  const [activeTab, setActiveTab] = useState("chat");
  const [conversations, setConversations] = useState([]);
  const [selectedConvId, setSelectedConvId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [suggestions, setSuggestions] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [loadingConv, setLoadingConv] = useState(false);
  const [error, setError] = useState("");

  // SQL Assistant state
  const [sqlQuestion, setSqlQuestion] = useState("");
  const [sqlLoading, setSqlLoading] = useState(false);
  const [sqlError, setSqlError] = useState("");
  const [sqlResult, setSqlResult] = useState(null);

  const bottomRef = useRef(null);

  const loadConversations = async () => {
    try {
      const res = await aiApi.listConversations();
      setConversations(res.data?.results || []);
    } catch {
      // Ignore sidebar fetch error
    }
  };

  useEffect(() => {
    loadConversations();
    aiApi
      .suggestions()
      .then((res) => setSuggestions(res.data?.suggestions || []))
      .catch(() => {});
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const handleSelectConversation = async (id) => {
    setSelectedConvId(id);
    setLoadingConv(true);
    setError("");
    try {
      const res = await aiApi.getConversation(id);
      setMessages(res.data?.messages || []);
    } catch (err) {
      setError(extractApiError(err, "Failed to load conversation history."));
    } finally {
      setLoadingConv(false);
    }
  };

  const handleNewChat = () => {
    setSelectedConvId(null);
    setMessages([]);
    setError("");
  };

  const handleDeleteConversation = async (e, id) => {
    e.stopPropagation();
    try {
      await aiApi.deleteConversation(id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (selectedConvId === id) {
        handleNewChat();
      }
    } catch (err) {
      setError(extractApiError(err, "Could not delete conversation."));
    }
  };

  const handleSendMessage = async (textOverride) => {
    const messageText = (textOverride ?? input).trim();
    if (!messageText || sending) return;

    setError("");
    setInput("");
    const optimisticUserMsg = {
      id: `temp-${Date.now()}`,
      role: "user",
      content: messageText,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUserMsg]);
    setSending(true);

    try {
      const res = await aiApi.chat({
        message: messageText,
        conversation_id: selectedConvId,
      });
      const data = res.data;
      setSelectedConvId(data.conversation_id);
      setMessages((prev) => [
        ...prev,
        {
          id: data.assistant_message_id,
          role: "assistant",
          content: data.reply,
          tools_used: data.tools_used,
          structured_data: data.structured_data,
          created_at: new Date().toISOString(),
        },
      ]);
      loadConversations();
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== optimisticUserMsg.id));
      setInput(messageText);
      setError(
        extractApiError(
          err,
          "AI request failed. Check that your LLM API key is configured in backend/.env."
        )
      );
    } finally {
      setSending(false);
    }
  };

  const handleRunSqlAssistant = async (e) => {
    e.preventDefault();
    if (!sqlQuestion.trim() || sqlLoading) return;
    setSqlError("");
    setSqlLoading(true);
    try {
      const res = await aiApi.sqlAssistant(sqlQuestion.trim());
      setSqlResult(res.data);
    } catch (err) {
      setSqlError(extractApiError(err, "SQL query could not be processed."));
    } finally {
      setSqlLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="AI Operations Workspace"
        description="Query business data with the LangGraph tool-calling agent or generate validated read-only SQL."
        actions={
          <div className="flex rounded-lg border border-zinc-800 bg-[#111114] p-1">
            <button
              type="button"
              onClick={() => setActiveTab("chat")}
              className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                activeTab === "chat"
                  ? "bg-red-600 text-white"
                  : "text-zinc-400 hover:text-zinc-200"
              }`}
            >
              <Bot className="h-3.5 w-3.5" />
              Business Agent
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("sql")}
              className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                activeTab === "sql"
                  ? "bg-red-600 text-white"
                  : "text-zinc-400 hover:text-zinc-200"
              }`}
            >
              <Database className="h-3.5 w-3.5" />
              SQL Assistant
            </button>
          </div>
        }
      />

      {activeTab === "chat" ? (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-4">
          {/* Conversation History Sidebar */}
          <Card className="lg:col-span-1">
            <CardHeader className="py-3">
              <CardTitle>Conversations</CardTitle>
              <Button size="sm" variant="secondary" onClick={handleNewChat}>
                <MessageSquarePlus className="h-3.5 w-3.5" />
                New
              </Button>
            </CardHeader>
            <div className="max-h-[540px] divide-y divide-zinc-800/70 overflow-y-auto">
              {conversations.length === 0 ? (
                <p className="p-4 text-xs text-zinc-500">
                  No past conversations yet. Ask a question to begin.
                </p>
              ) : (
                conversations.map((conv) => (
                  <div
                    key={conv.id}
                    onClick={() => handleSelectConversation(conv.id)}
                    className={`flex cursor-pointer items-center justify-between gap-2 px-4 py-3 text-xs transition-colors ${
                      selectedConvId === conv.id
                        ? "bg-red-600/10 text-zinc-100"
                        : "text-zinc-400 hover:bg-zinc-900/70 hover:text-zinc-200"
                    }`}
                  >
                    <div className="min-w-0 flex-1">
                      <p className="truncate font-medium">{conv.title}</p>
                      <p className="mt-0.5 text-[11px] text-zinc-500">
                        {formatDateTime(conv.updated_at)}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => handleDeleteConversation(e, conv.id)}
                      className="rounded p-1 text-zinc-500 hover:bg-zinc-800 hover:text-red-400"
                      title="Delete conversation"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))
              )}
            </div>
          </Card>

          {/* Chat Area */}
          <Card className="flex h-[620px] flex-col lg:col-span-3">
            <div className="flex-1 space-y-4 overflow-y-auto p-5">
              {error && <ErrorAlert message={error} onDismiss={() => setError("")} />}

              {loadingConv ? (
                <div className="flex h-full items-center justify-center">
                  <Loader2 className="h-6 w-6 animate-spin text-red-500" />
                </div>
              ) : messages.length === 0 ? (
                <div className="flex h-full flex-col items-center justify-center text-center">
                  <div className="mb-3 rounded-xl border border-red-500/30 bg-red-600/10 p-3 text-red-400">
                    <Sparkles className="h-6 w-6" />
                  </div>
                  <h3 className="text-sm font-semibold text-zinc-100">
                    Ask your Business Operations Agent
                  </h3>
                  <p className="mt-1 max-w-md text-xs text-zinc-400">
                    Retrieve live metrics, analyze products and customers, generate reports,
                    or propose approval-gated tasks.
                  </p>
                  <div className="mt-5 grid w-full max-w-2xl grid-cols-1 gap-2 sm:grid-cols-2">
                    {suggestions.slice(0, 6).map((q) => (
                      <button
                        key={q}
                        type="button"
                        onClick={() => handleSendMessage(q)}
                        className="rounded-lg border border-zinc-800 bg-[#09090b] px-3 py-2.5 text-left text-xs text-zinc-300 transition-colors hover:border-red-500/50 hover:text-white"
                      >
                        {q}
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                messages.map((msg) => (
                  <div
                    key={msg.id}
                    className={`flex ${
                      msg.role === "user" ? "justify-end" : "justify-start"
                    }`}
                  >
                    <div
                      className={`max-w-[85%] rounded-xl border px-4 py-3 text-sm ${
                        msg.role === "user"
                          ? "border-red-500/30 bg-red-600/15 text-zinc-100"
                          : "border-zinc-800 bg-[#16161b] text-zinc-200"
                      }`}
                    >
                      {msg.role === "assistant" &&
                        Array.isArray(msg.tools_used) &&
                        msg.tools_used.length > 0 && (
                          <div className="mb-2 flex flex-wrap gap-1.5">
                            {msg.tools_used.map((t, idx) => (
                              <span
                                key={idx}
                                className="inline-flex items-center gap-1 rounded border border-zinc-700 bg-zinc-900 px-2 py-0.5 text-[11px] text-zinc-300"
                              >
                                <Wrench className="h-3 w-3 text-red-400" />
                                {t.tool} ({t.status})
                              </span>
                            ))}
                          </div>
                        )}
                      <p className="whitespace-pre-wrap leading-relaxed">
                        {msg.content}
                      </p>
                      {msg.role === "assistant" && (
                        <StructuredBlock data={msg.structured_data} onError={setError} />
                      )}
                    </div>
                  </div>
                ))
              )}

              {sending && (
                <div className="flex justify-start">
                  <div className="flex items-center gap-2 rounded-xl border border-zinc-800 bg-[#16161b] px-4 py-3 text-xs text-zinc-300">
                    <Loader2 className="h-4 w-4 animate-spin text-red-500" />
                    Analyzing request and running business tools...
                  </div>
                </div>
              )}
              <div ref={bottomRef} />
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSendMessage();
              }}
              className="flex items-center gap-2 border-t border-zinc-800 p-4"
            >
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask about sales, pending payments, employee performance, or create a task..."
                className="flex-1 rounded-lg border border-zinc-800 bg-[#09090b] px-3.5 py-2.5 text-sm text-zinc-100 placeholder-zinc-500 focus:border-red-500/70 focus:outline-none"
                disabled={sending}
              />
              <Button type="submit" disabled={sending || !input.trim()}>
                <Send className="h-4 w-4" />
                Send
              </Button>
            </form>
          </Card>
        </div>
      ) : (
        <Card>
          <CardHeader>
            <CardTitle subtitle="Natural-language queries validated as read-only SELECT statements against approved tables">
              AI-Powered Read-Only SQL Assistant
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {sqlError && (
              <ErrorAlert message={sqlError} onDismiss={() => setSqlError("")} />
            )}
            <form onSubmit={handleRunSqlAssistant} className="flex flex-col gap-3 sm:flex-row">
              <input
                type="text"
                value={sqlQuestion}
                onChange={(e) => setSqlQuestion(e.target.value)}
                placeholder="e.g. Show me the top five customers by total purchases"
                className="flex-1 rounded-lg border border-zinc-800 bg-[#09090b] px-3.5 py-2.5 text-sm text-zinc-100 placeholder-zinc-500 focus:border-red-500/70 focus:outline-none"
              />
              <Button type="submit" disabled={sqlLoading || !sqlQuestion.trim()}>
                {sqlLoading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Database className="h-4 w-4" />
                )}
                {sqlLoading ? "Running..." : "Query Data"}
              </Button>
            </form>

            {sqlResult ? (
              <div className="space-y-4 pt-2">
                <div className="rounded-lg border border-zinc-800 bg-[#09090b] p-4">
                  <p className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                    Validated SQL
                  </p>
                  <pre className="mt-2 overflow-x-auto text-xs text-red-300">
                    {sqlResult.sql}
                  </pre>
                </div>
                <div className="rounded-lg border border-zinc-800 bg-[#16161b] p-4 text-sm text-zinc-200">
                  {sqlResult.explanation}
                </div>
                <StructuredBlock
                  data={{
                    type: "table",
                    headers: sqlResult.columns,
                    rows: sqlResult.rows,
                  }}
                />
              </div>
            ) : (
              <EmptyState
                icon={Database}
                title="Ask a data question in plain English"
                description="All AI-generated SQL is parsed, checked against approved tables and columns, limited, and executed read-only."
              />
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
