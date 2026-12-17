import { useEffect, useState } from "react";
import { Download, FileBarChart2, FileSpreadsheet } from "lucide-react";
import { reportsApi } from "../api/services";
import { extractApiError } from "../api/client";
import {
  Button,
  Card,
  DataTable,
  ErrorAlert,
  LoadingState,
  PageHeader,
  StatCard,
} from "../components/ui";

const REPORT_OPTIONS = [
  { key: "monthly_sales", label: "Monthly Sales", type: "sales", period: "monthly" },
  { key: "weekly_sales", label: "Weekly Sales", type: "sales", period: "weekly" },
  { key: "daily_sales", label: "Daily Sales", type: "sales", period: "daily" },
  { key: "customers", label: "Customer Activity", type: "customers" },
  { key: "products", label: "Product Performance", type: "products" },
  { key: "employees", label: "Employee Performance", type: "employees" },
];

export function ReportsPage() {
  const [selectedKey, setSelectedKey] = useState("monthly_sales");
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState("");
  const [error, setError] = useState("");

  const currentOption = REPORT_OPTIONS.find((r) => r.key === selectedKey);

  const loadReport = async () => {
    if (!currentOption) return;
    setLoading(true);
    setError("");
    try {
      const params = currentOption.period ? { period: currentOption.period } : {};
      const res = await reportsApi.fetch(currentOption.type, params);
      setReport(res.data);
    } catch (err) {
      setError(extractApiError(err, "Failed to generate report."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReport();
  }, [selectedKey]);

  const handleDownload = async (format) => {
    if (!currentOption) return;
    setDownloading(format);
    setError("");
    try {
      const params = {
        ...(currentOption.period ? { period: currentOption.period } : {}),
        export: format,
      };
      await reportsApi.download(
        currentOption.type,
        params,
        `${selectedKey}_report.${format}`
      );
    } catch (err) {
      setError(extractApiError(err, `Failed to export ${format.toUpperCase()}.`));
    } finally {
      setDownloading("");
    }
  };

  const rows = report?.rows || [];
  const tableColumns =
    rows.length > 0
      ? Object.keys(rows[0]).map((key) => ({
          key,
          label: key.replace(/_/g, " "),
        }))
      : [];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Business Reports"
        description="Generate live database reports and export them as CSV or PDF."
        actions={
          <>
            <Button
              variant="secondary"
              size="sm"
              disabled={Boolean(downloading)}
              onClick={() => handleDownload("csv")}
            >
              <FileSpreadsheet className="h-4 w-4" />
              {downloading === "csv" ? "Exporting..." : "Download CSV"}
            </Button>
            <Button
              size="sm"
              disabled={Boolean(downloading)}
              onClick={() => handleDownload("pdf")}
            >
              <Download className="h-4 w-4" />
              {downloading === "pdf" ? "Exporting..." : "Download PDF"}
            </Button>
          </>
        }
      />

      {error && <ErrorAlert message={error} onDismiss={() => setError("")} />}

      <div className="flex flex-wrap gap-2">
        {REPORT_OPTIONS.map((opt) => (
          <button
            key={opt.key}
            type="button"
            onClick={() => setSelectedKey(opt.key)}
            className={`flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium transition-colors ${
              selectedKey === opt.key
                ? "border-red-500/40 bg-red-600/15 text-zinc-100"
                : "border-zinc-800 bg-[#111114] text-zinc-400 hover:text-zinc-200"
            }`}
          >
            <FileBarChart2 className="h-3.5 w-3.5" />
            {opt.label}
          </button>
        ))}
      </div>

      {report?.summary && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Object.entries(report.summary).map(([key, val]) => (
            <StatCard
              key={key}
              title={key.replace(/_/g, " ")}
              value={String(val)}
            />
          ))}
        </div>
      )}

      <Card>
        {loading ? (
          <LoadingState message="Building report from database..." />
        ) : (
          <DataTable
            keyField="__idx"
            data={rows.map((r, i) => ({ ...r, __idx: i }))}
            columns={tableColumns}
            emptyMessage="No records found for this report."
          />
        )}
      </Card>
    </div>
  );
}
