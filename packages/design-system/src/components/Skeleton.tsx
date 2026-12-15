export interface SkeletonProps {
  className?: string;
}

export function Skeleton({ className = "h-4 w-full" }: SkeletonProps) {
  return (
    <div
      aria-hidden="true"
      className={`animate-pulse rounded-lg bg-[#FFF1BD]/70 ${className}`}
    />
  );
}

export function CardSkeletonGrid({
  count = 6,
  columnsClass = "grid gap-5 sm:grid-cols-2 lg:grid-cols-3",
}: {
  count?: number;
  columnsClass?: string;
}) {
  return (
    <div className={columnsClass} aria-label="Loading content">
      {Array.from({ length: count }).map((_, idx) => (
        <div
          key={idx}
          className="overflow-hidden rounded-2xl border border-[#EAEAEA] bg-white p-4 shadow-card"
        >
          <Skeleton className="mb-4 h-44 w-full rounded-xl" />
          <Skeleton className="mb-2 h-4 w-3/4" />
          <Skeleton className="mb-4 h-3 w-1/2" />
          <div className="flex items-center justify-between border-t border-[#EAEAEA] pt-3">
            <Skeleton className="h-5 w-20" />
            <Skeleton className="h-8 w-24 rounded-xl" />
          </div>
        </div>
      ))}
    </div>
  );
}
