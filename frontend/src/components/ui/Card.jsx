export function Card({ children, className = "" }) {
  return (
    <div
      className={`rounded-xl border border-zinc-800/90 bg-[#111114] shadow-sm ${className}`}
    >
      {children}
    </div>
  );
}

export function CardHeader({ children, className = "" }) {
  return (
    <div
      className={`flex flex-wrap items-center justify-between gap-3 border-b border-zinc-800/80 px-5 py-4 ${className}`}
    >
      {children}
    </div>
  );
}

export function CardTitle({ children, subtitle }) {
  return (
    <div>
      <h3 className="text-sm font-semibold tracking-tight text-zinc-100">
        {children}
      </h3>
      {subtitle && <p className="mt-0.5 text-xs text-zinc-400">{subtitle}</p>}
    </div>
  );
}

export function CardContent({ children, className = "" }) {
  return <div className={`p-5 ${className}`}>{children}</div>;
}
