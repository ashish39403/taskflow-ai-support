import type { ReactNode } from "react";

import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";

export function KpiCard({
  label,
  value,
  hint,
  icon,
  trend,
  className,
  valueClassName,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  icon?: ReactNode;
  trend?: ReactNode;
  className?: string;
  valueClassName?: string;
}) {
  return (
    <Card className={cn("shadow-none", className)}>
      <CardContent className="p-4">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0 space-y-1.5">
            <p className="text-xs font-medium text-muted-foreground">{label}</p>
            <p
              className={cn(
                "text-2xl font-semibold tracking-tight tabular-nums",
                valueClassName,
              )}
            >
              {value}
            </p>
            {hint ? (
              <p className="text-xs text-muted-foreground">{hint}</p>
            ) : null}
          </div>
          <div className="flex shrink-0 flex-col items-end gap-1">
            {icon ? (
              <div
                className="rounded-md bg-muted p-1.5 text-muted-foreground"
                aria-hidden="true"
              >
                {icon}
              </div>
            ) : null}
            {trend}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
