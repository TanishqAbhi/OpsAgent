const VARIANTS = {
  primary:
    "bg-red-600 hover:bg-red-500 text-white border border-red-500/40 shadow-sm",
  secondary:
    "bg-zinc-800 hover:bg-zinc-700 text-zinc-100 border border-zinc-700",
  outline:
    "bg-transparent hover:bg-zinc-800/80 text-zinc-200 border border-zinc-700",
  ghost:
    "bg-transparent hover:bg-zinc-800 text-zinc-300 border border-transparent",
  danger:
    "bg-red-950/70 hover:bg-red-900/80 text-red-200 border border-red-800/60",
};

const SIZES = {
  sm: "px-3 py-1.5 text-xs",
  md: "px-4 py-2 text-sm",
  lg: "px-5 py-2.5 text-sm",
};

export function Button({
  children,
  variant = "primary",
  size = "md",
  className = "",
  type = "button",
  disabled = false,
  ...props
}) {
  return (
    <button
      type={type}
      disabled={disabled}
      className={`inline-flex items-center justify-center gap-2 rounded-lg font-medium transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-red-500/40 disabled:cursor-not-allowed disabled:opacity-50 ${
        VARIANTS[variant] || VARIANTS.primary
      } ${SIZES[size] || SIZES.md} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
