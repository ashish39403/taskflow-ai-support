import { cn } from "@/lib/utils";

/** Original Taskflow mark: a ticket checklist glyph in a restrained teal block. */
export function Logo({ className }: { className?: string }) {
  return (
    <div className={cn("flex items-center gap-2", className)}>
      <svg
        width="28"
        height="28"
        viewBox="0 0 32 32"
        aria-hidden="true"
        className="shrink-0"
      >
        <rect width="32" height="32" rx="7" className="fill-tf-brand" />
        <path
          d="M9 10.5h14M9 16h9.5M9 21.5h5"
          stroke="var(--tf-brand-foreground)"
          strokeWidth="2.4"
          strokeLinecap="round"
          fill="none"
        />
        <circle cx="23.5" cy="21.5" r="2.4" className="fill-tf-brand-subtle" />
      </svg>
      <span className="text-[15px] font-semibold tracking-tight text-foreground">
        Taskflow
      </span>
    </div>
  );
}
