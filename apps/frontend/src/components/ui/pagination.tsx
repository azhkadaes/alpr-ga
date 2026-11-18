import { ChevronLeft, ChevronRight, MoreHorizontal } from "lucide-react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type PaginationProps = {
  currentPage: number;
  totalPages: number;
  onPageChange: (page: number) => void;
  className?: string;
};

type PageItem = number | `ellipsis-${number}`;

function getPageItems(currentPage: number, totalPages: number): PageItem[] {
  const visiblePages = new Set([1, totalPages]);
  for (let page = currentPage - 1; page <= currentPage + 1; page += 1) {
    if (page > 0 && page <= totalPages) visiblePages.add(page);
  }

  const pages = [...visiblePages].sort((a, b) => a - b);
  const items: PageItem[] = [];
  let previous = 0;

  for (const page of pages) {
    if (page - previous === 2) items.push(previous + 1);
    else if (page - previous > 2) items.push(`ellipsis-${page}`);
    items.push(page);
    previous = page;
  }

  return items;
}

export function Pagination({ currentPage, totalPages, onPageChange, className }: PaginationProps) {
  if (totalPages <= 1) return null;

  return (
    <nav aria-label="Navigasi halaman" className={className}>
      <ul className="flex items-center justify-center gap-1.5">
        <li>
          <Button
            variant="outline"
            onClick={() => onPageChange(currentPage - 1)}
            disabled={currentPage <= 1}
            aria-label="Halaman sebelumnya"
            className="gap-1 px-3"
          >
            <ChevronLeft className="size-4" aria-hidden />
            <span className="hidden sm:inline">Sebelumnya</span>
          </Button>
        </li>
        {getPageItems(currentPage, totalPages).map((item) => (
          <li key={item}>
            {typeof item === "number" ? (
              <Button
                variant={item === currentPage ? "outline" : "ghost"}
                size="icon"
                onClick={() => onPageChange(item)}
                aria-label={`Halaman ${item}`}
                aria-current={item === currentPage ? "page" : undefined}
                className={cn(
                  "tabular-nums",
                  item !== currentPage && "hidden sm:inline-flex",
                  item === currentPage && "border-primary/40 bg-primary/10 text-primary",
                )}
              >
                {item}
              </Button>
            ) : (
              <span
                className="hidden size-11 items-center justify-center text-muted-foreground sm:flex"
                aria-hidden="true"
              >
                <MoreHorizontal className="size-4" />
              </span>
            )}
          </li>
        ))}
        <li>
          <Button
            variant="outline"
            onClick={() => onPageChange(currentPage + 1)}
            disabled={currentPage >= totalPages}
            aria-label="Halaman berikutnya"
            className="gap-1 px-3"
          >
            <span className="hidden sm:inline">Berikutnya</span>
            <ChevronRight className="size-4" aria-hidden />
          </Button>
        </li>
      </ul>
    </nav>
  );
}
