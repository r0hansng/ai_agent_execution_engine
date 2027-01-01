import type {
  ButtonHTMLAttributes,
  InputHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from "react";

export function cn(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(" ");
}

/* ---------------------------------- Button --------------------------------- */

type ButtonVariant = "primary" | "secondary" | "danger" | "ghost";

const buttonVariants: Record<ButtonVariant, string> = {
  primary:
    "bg-[#1d1d1f] text-white border border-[#1d1d1f] hover:bg-black focus-visible:outline-[#1d1d1f]",
  secondary:
    "bg-white text-[#1d1d1f] border border-neutral-300 hover:bg-neutral-50 focus-visible:outline-[#1d1d1f]",
  danger:
    "bg-white text-[#1d1d1f] border border-neutral-300 hover:border-black hover:bg-neutral-50 focus-visible:outline-[#1d1d1f]",
  ghost:
    "text-neutral-600 hover:bg-neutral-100 hover:text-[#1d1d1f] focus-visible:outline-[#1d1d1f]",
};

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  loading?: boolean;
}

export function Button({
  variant = "primary",
  loading = false,
  className,
  children,
  disabled,
  ...props
}: ButtonProps) {
  return (
    <button
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-full px-4 py-2 text-[13px] font-medium tracking-[-0.01em] transition-colors",
        "focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2",
        "disabled:cursor-not-allowed disabled:opacity-40",
        buttonVariants[variant],
        className,
      )}
      disabled={disabled || loading}
      {...props}
    >
      {loading && <Spinner className="h-4 w-4 border-current border-t-transparent" />}
      {children}
    </button>
  );
}

/* --------------------------------- Spinner --------------------------------- */

export function Spinner({ className }: { className?: string }) {
  return (
    <span
      aria-label="Loading"
      className={cn(
        "inline-block h-5 w-5 animate-spin-slow rounded-full border-2 border-neutral-300 border-t-black",
        className,
      )}
    />
  );
}

/* ---------------------------------- Card ----------------------------------- */

export function Card({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={cn(
        "rounded-2xl border border-neutral-200/80 bg-white",
        className,
      )}
    >
      {children}
    </section>
  );
}

export function CardHeader({
  title,
  description,
  action,
}: {
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <header className="flex items-start justify-between gap-4 border-b border-neutral-200 px-5 py-4">
      <div>
        <h2 className="text-sm font-semibold text-black">{title}</h2>
        {description && (
          <p className="mt-0.5 text-sm text-neutral-600">{description}</p>
        )}
      </div>
      {action}
    </header>
  );
}

/* --------------------------------- Forms ----------------------------------- */

export function Field({
  label,
  htmlFor,
  hint,
  error,
  children,
}: {
  label: string;
  htmlFor?: string;
  hint?: string;
  error?: string | null;
  children: ReactNode;
}) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={htmlFor} className="block text-sm font-medium text-black">
        {label}
      </label>
      {children}
      {error ? (
        <p className="text-xs font-medium text-black underline">{error}</p>
      ) : hint ? (
        <p className="text-xs text-neutral-500">{hint}</p>
      ) : null}
    </div>
  );
}

const inputClass =
  "w-full rounded-xl border border-neutral-200 bg-[#f5f5f7] px-3.5 py-2.5 text-sm text-[#1d1d1f] placeholder:text-neutral-400 transition-colors focus:border-[#1d1d1f] focus:bg-white focus:outline-none disabled:opacity-50";

export function TextInput({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cn(inputClass, className)} {...props} />;
}

export function TextArea({
  className,
  ...props
}: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea className={cn(inputClass, "min-h-[110px] font-sans", className)} {...props} />;
}

export function Select({
  className,
  children,
  ...props
}: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select className={cn(inputClass, "pr-8", className)} {...props}>
      {children}
    </select>
  );
}

/* --------------------------------- Alert ----------------------------------- */

export function Alert({
  tone = "error",
  children,
}: {
  tone?: "error" | "success" | "info";
  children: ReactNode;
}) {
  const tones = {
    error: "border-black bg-neutral-100 text-black font-medium",
    success: "border-neutral-300 bg-white text-black",
    info: "border-neutral-200 bg-neutral-50 text-neutral-800",
  };
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={cn("rounded-md border px-3.5 py-2.5 text-sm", tones[tone])}
    >
      {children}
    </div>
  );
}

/* --------------------------------- Badge ----------------------------------- */

const statusStyles: Record<string, string> = {
  completed: "border-black bg-black text-white",
  success: "border-black bg-black text-white",
  ok: "border-black bg-black text-white",
  failed: "border-black bg-white text-black font-semibold",
  error: "border-black bg-white text-black font-semibold",
  timed_out: "border-black border-dashed bg-white text-black",
  blocked: "border-black border-dashed bg-white text-black",
  running: "border-neutral-500 bg-neutral-100 text-black",
  queued: "border-neutral-300 bg-white text-neutral-600",
  cancelled: "border-neutral-300 bg-neutral-50 text-neutral-500",
  retrying: "border-neutral-400 bg-neutral-100 text-neutral-800",
};

export function StatusBadge({ status }: { status: string }) {
  const style = statusStyles[status] ?? "border-neutral-300 bg-white text-neutral-700";
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium tracking-[-0.01em]",
        style,
      )}
    >
      {status.replace(/_/g, " ")}
    </span>
  );
}

export function Badge({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border border-neutral-200 bg-[#f5f5f7] px-2.5 py-0.5 text-[11px] font-medium text-[#1d1d1f]",
        className,
      )}
    >
      {children}
    </span>
  );
}

/* ------------------------------- Empty state ------------------------------- */

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-6 py-12 text-center">
      <h3 className="text-sm font-semibold text-black">{title}</h3>
      {description && <p className="max-w-sm text-sm text-neutral-600">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

/* -------------------------------- JSON block ------------------------------- */

export function JsonBlock({ value, className }: { value: unknown; className?: string }) {
  const text = typeof value === "string" ? value : JSON.stringify(value, null, 2);
  return (
    <pre
      className={cn(
        "max-h-80 overflow-auto rounded-md border border-neutral-200 bg-neutral-50 p-3 text-xs leading-relaxed text-black",
        className,
      )}
    >
      {text}
    </pre>
  );
}

export function PageHeader({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-[-0.025em] text-[#1d1d1f]">{title}</h1>
        {description && <p className="mt-1 text-sm text-neutral-500">{description}</p>}
      </div>
      {action}
    </div>
  );
}
