"use client";

import { useMemo, useState, type ReactNode } from "react";
import { EmptyState } from "./EmptyState";
import {
  ArrowUpDownIcon,
  ChevronDownIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  ChevronUpIcon,
  PackageIcon,
  SearchIcon,
} from "./Icons";

export interface DataTableColumn<T> {
  key: string;
  header: string;
  align?: "left" | "right";
  sortValue?: (row: T) => string | number;
  render: (row: T) => ReactNode;
  widthClass?: string;
}

export interface DataTableProps<T> {
  rows: T[];
  columns: Array<DataTableColumn<T>>;
  getRowKey: (row: T) => string;
  searchPlaceholder?: string;
  searchValue?: string;
  onSearchChange?: (value: string) => void;
  filterSlot?: ReactNode;
  pageSize?: number;
  emptyTitle?: string;
  emptyDescription?: string;
  emptyIcon?: ReactNode;
  toolbarExtra?: ReactNode;
}

export function DataTable<T>({
  rows,
  columns,
  getRowKey,
  searchPlaceholder = "Search records...",
  searchValue,
  onSearchChange,
  filterSlot,
  pageSize = 10,
  emptyTitle = "No Matching Records",
  emptyDescription = "Adjust filters or search terms to view matching entries.",
  emptyIcon,
  toolbarExtra,
}: DataTableProps<T>) {
  const [sortKey, setSortKey] = useState<string | null>(null);
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");
  const [page, setPage] = useState(1);

  const sortedRows = useMemo(() => {
    if (!sortKey) return rows;
    const col = columns.find((c) => c.key === sortKey);
    if (!col?.sortValue) return rows;
    const getter = col.sortValue;
    return [...rows].sort((a, b) => {
      const av = getter(a);
      const bv = getter(b);
      let cmp = 0;
      if (typeof av === "number" && typeof bv === "number") {
        cmp = av - bv;
      } else {
        cmp = String(av).localeCompare(String(bv), undefined, {
          numeric: true,
          sensitivity: "base",
        });
      }
      return sortDir === "asc" ? cmp : -cmp;
    });
  }, [columns, rows, sortDir, sortKey]);

  const totalPages = Math.max(1, Math.ceil(sortedRows.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const startIdx = (safePage - 1) * pageSize;
  const pagedRows = sortedRows.slice(startIdx, startIdx + pageSize);

  function handleSort(key: string) {
    setPage(1);
    if (sortKey === key) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(key);
      setSortDir("asc");
    }
  }

  const showToolbar = Boolean(onSearchChange || filterSlot || toolbarExtra);

  return (
    <div className="w-full max-w-full overflow-hidden rounded-xl border border-[#EAEAEA] bg-white">
      {showToolbar && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#EAEAEA] px-4 py-3">
          <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2.5">
            {onSearchChange && (
              <div className="relative w-full min-w-0 flex-1 sm:min-w-[220px] sm:max-w-md">
                <SearchIcon
                  size={14}
                  className="pointer-events-none absolute left-3 top-2.5 text-[#737373]"
                />
                <input
                  value={searchValue ?? ""}
                  onChange={(e) => {
                    setPage(1);
                    onSearchChange(e.target.value);
                  }}
                  placeholder={searchPlaceholder}
                  className="w-full rounded-lg border border-[#EAEAEA] bg-[#FFF9E8]/50 py-1.5 pl-8 pr-3 text-sm text-[#242424] placeholder:text-[#737373] focus:border-[#D99B00] focus:bg-white focus:outline-none"
                />
              </div>
            )}
            {filterSlot}
          </div>
          {toolbarExtra && <div className="shrink-0">{toolbarExtra}</div>}
        </div>
      )}

      {pagedRows.length === 0 ? (
        <div className="p-6">
          <EmptyState
            icon={emptyIcon ?? <PackageIcon size={20} />}
            title={emptyTitle}
            description={emptyDescription}
          />
        </div>
      ) : (
        <>
          <div className="w-full max-w-full overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-[#EAEAEA] text-[11px] font-semibold uppercase tracking-wider text-[#737373]">
                  {columns.map((col) => {
                    const sortable = Boolean(col.sortValue);
                    const active = sortKey === col.key;
                    return (
                      <th
                        key={col.key}
                        className={`px-4 py-3 font-semibold ${
                          col.align === "right" ? "text-right" : "text-left"
                        } ${col.widthClass ?? ""}`}
                      >
                        {sortable ? (
                          <button
                            type="button"
                            onClick={() => handleSort(col.key)}
                            className={`inline-flex items-center gap-1 transition hover:text-[#242424] ${
                              col.align === "right" ? "flex-row-reverse" : ""
                            }`}
                          >
                            <span>{col.header}</span>
                            {active ? (
                              sortDir === "asc" ? (
                                <ChevronUpIcon
                                  size={12}
                                  className="text-[#D99B00]"
                                />
                              ) : (
                                <ChevronDownIcon
                                  size={12}
                                  className="text-[#D99B00]"
                                />
                              )
                            ) : (
                              <ArrowUpDownIcon
                                size={11}
                                className="opacity-45"
                              />
                            )}
                          </button>
                        ) : (
                          col.header
                        )}
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EAEAEA]">
                {pagedRows.map((row) => (
                  <tr
                    key={getRowKey(row)}
                    className="transition-colors hover:bg-[#FFF9E8]/70"
                  >
                    {columns.map((col) => (
                      <td
                        key={col.key}
                        className={`px-4 py-3 text-[#242424] ${
                          col.align === "right" ? "text-right tabular-nums" : ""
                        }`}
                      >
                        {col.render(row)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#EAEAEA] px-4 py-2.5 text-xs text-[#737373]">
            <span>
              Showing{" "}
              <strong className="text-[#242424]">
                {startIdx + 1}–{Math.min(startIdx + pageSize, sortedRows.length)}
              </strong>{" "}
              of <strong className="text-[#242424]">{sortedRows.length}</strong>
            </span>
            {totalPages > 1 && (
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  disabled={safePage <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="inline-flex h-7 w-7 items-center justify-center rounded-md border border-[#EAEAEA] bg-white text-[#242424] hover:border-[#D99B00] disabled:opacity-40"
                  aria-label="Previous page"
                >
                  <ChevronLeftIcon size={13} />
                </button>
                <span className="px-2 font-medium text-[#242424]">
                  Page {safePage} of {totalPages}
                </span>
                <button
                  type="button"
                  disabled={safePage >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  className="inline-flex h-7 w-7 items-center justify-center rounded-md border border-[#EAEAEA] bg-white text-[#242424] hover:border-[#D99B00] disabled:opacity-40"
                  aria-label="Next page"
                >
                  <ChevronRightIcon size={13} />
                </button>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
