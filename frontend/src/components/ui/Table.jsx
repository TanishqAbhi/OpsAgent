export function DataTable({ columns, data, emptyMessage = "No records found.", keyField = "id" }) {
  if (!data || data.length === 0) {
    return (
      <div className="py-10 text-center text-sm text-zinc-500">
        {emptyMessage}
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-left text-sm">
        <thead>
          <tr className="border-b border-zinc-800 text-xs font-medium uppercase tracking-wider text-zinc-400">
            {columns.map((col) => (
              <th key={col.key} className={`px-4 py-3 ${col.headerClassName || ""}`}>
                {col.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-zinc-800/70">
          {data.map((row, idx) => (
            <tr
              key={row[keyField] ?? idx}
              className="transition-colors hover:bg-zinc-900/60"
            >
              {columns.map((col) => (
                <td
                  key={col.key}
                  className={`px-4 py-3 text-zinc-200 ${col.cellClassName || ""}`}
                >
                  {col.render ? col.render(row) : row[col.key] ?? "—"}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
