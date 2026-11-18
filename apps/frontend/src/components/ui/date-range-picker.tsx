import { format, parseISO } from "date-fns";
import { id } from "date-fns/locale";
import { CalendarDays } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Calendar } from "@/components/ui/calendar";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { cn } from "@/lib/utils";

type DateRangePickerProps = {
  from: string;
  to: string;
  onChange: (from: string, to: string) => void;
  id?: string;
  className?: string;
};

function parseDate(value: string) {
  return value ? parseISO(value) : undefined;
}

function formatDate(value: Date) {
  return format(value, "d MMM yyyy", { locale: id });
}

function formatValue(value: string) {
  const date = parseDate(value);
  return date ? formatDate(date) : "";
}

function DateRangePicker({ from, to, onChange, id, className }: DateRangePickerProps) {
  const start = parseDate(from);
  const end = parseDate(to);
  const selected = start ? { from: start, to: end } : undefined;
  const label = start
    ? end
      ? `${formatDate(start)} – ${formatDate(end)}`
      : `${formatDate(start)} – pilih tanggal akhir`
    : "Pilih rentang tanggal";

  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button
          id={id}
          type="button"
          variant="outline"
          aria-label={`Rentang tanggal: ${label}`}
          className={cn(
            "h-11 min-h-11 w-full justify-between gap-3 rounded-lg px-3 text-left font-normal shadow-none hover:shadow-none",
            !start && "text-muted-foreground",
            className,
          )}
        >
          <span className="flex min-w-0 items-center gap-2">
            <CalendarDays className="size-4 shrink-0 text-muted-foreground" aria-hidden />
            <span className="truncate">{label}</span>
          </span>
        </Button>
      </PopoverTrigger>
      <PopoverContent
        align="start"
        className="max-h-[var(--radix-popover-content-available-height)] max-w-[calc(100vw-2rem)] overflow-y-auto"
      >
        <p className="sr-only" aria-live="polite">
          {start
            ? end
              ? `${formatValue(from)} sampai ${formatValue(to)}`
              : "Pilih tanggal akhir"
            : "Pilih tanggal mulai"}
        </p>
        <Calendar
          mode="range"
          selected={selected}
          defaultMonth={start ?? end ?? new Date()}
          onSelect={(range) =>
            onChange(
              range?.from ? format(range.from, "yyyy-MM-dd") : "",
              range?.to ? format(range.to, "yyyy-MM-dd") : "",
            )
          }
          autoFocus
        />
      </PopoverContent>
    </Popover>
  );
}

export { DateRangePicker };
