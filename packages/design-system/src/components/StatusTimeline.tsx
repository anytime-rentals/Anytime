import { CheckCircleIcon } from "./Icons";

export interface TimelineStep {
  key: string;
  label: string;
  caption?: string;
  status: "done" | "current" | "upcoming" | "error";
}

export interface StatusTimelineProps {
  steps: TimelineStep[];
  className?: string;
}

export function StatusTimeline({ steps, className = "" }: StatusTimelineProps) {
  return (
    <ol
      className={`grid gap-2 sm:grid-cols-2 lg:flex lg:items-center lg:gap-0 ${className}`}
    >
      {steps.map((step, index) => {
        const isLast = index === steps.length - 1;
        const badgeStyle =
          step.status === "done"
            ? "border-[#1E7E4E] bg-[#1E7E4E] text-white"
            : step.status === "current"
              ? "border-[#D99A36] bg-[#D99A36]/15 text-[#8A5B12] ring-2 ring-[#D99A36]/25"
              : step.status === "error"
                ? "border-[#B9382C] bg-[#B9382C]/10 text-[#B9382C]"
                : "border-[#DCE1E5] bg-[#F8FAFB] text-[#5C6873]";

        const textStyle =
          step.status === "upcoming"
            ? "text-[#5C6873]"
            : step.status === "error"
              ? "text-[#B9382C]"
              : "text-[#172B40]";

        return (
          <li
            key={step.key}
            className="flex flex-1 items-center gap-2.5 lg:min-w-0"
          >
            <div className="flex min-w-0 items-center gap-2">
              <span
                className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full border text-[11px] font-bold transition ${badgeStyle}`}
              >
                {step.status === "done" ? (
                  <CheckCircleIcon size={14} />
                ) : (
                  index + 1
                )}
              </span>
              <div className="min-w-0">
                <p className={`truncate text-xs font-semibold ${textStyle}`}>
                  {step.label}
                </p>
                {step.caption && (
                  <p className="truncate text-[11px] text-[#5C6873]">
                    {step.caption}
                  </p>
                )}
              </div>
            </div>
            {!isLast && (
              <div
                aria-hidden="true"
                className={`mx-2 hidden h-0.5 flex-1 rounded lg:block ${
                  step.status === "done" ? "bg-[#1E7E4E]/50" : "bg-[#DCE1E5]"
                }`}
              />
            )}
          </li>
        );
      })}
    </ol>
  );
}
