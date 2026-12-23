import { ChevronDown } from "lucide-react";
import { useState, type ReactNode } from "react";

/** A group that folds. It opens by itself only once, so a filter change never closes it. */
export function FilterGroup({
  testId,
  title,
  open,
  children,
}: {
  testId: string;
  title: string;
  open: boolean;
  children: ReactNode;
}) {
  const [initial] = useState(open);
  return (
    <details
      data-testid={testId}
      open={initial}
      className="group border-t border-line pt-2 first:border-t-0 first:pt-0"
    >
      <summary className="flex min-h-11 list-none items-center justify-between text-sm font-semibold text-ink [&::-webkit-details-marker]:hidden">
        {title}
        <ChevronDown
          aria-hidden="true"
          className="size-4 text-soft transition-transform group-open:rotate-180"
        />
      </summary>
      <div className="space-y-3 pb-2">{children}</div>
    </details>
  );
}
