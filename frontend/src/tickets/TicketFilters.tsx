import { Search, X } from "lucide-react";

import {
  PROCESSING_STATUSES,
  TICKET_CATEGORIES,
  TICKET_PRIORITIES,
  TICKET_STATES,
  type TicketFilters as TicketFiltersValue,
} from "@/api/contracts";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

const ALL = "all";

function FilterSelect({
  id,
  label,
  value,
  onChange,
  options,
  placeholder = "All",
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: readonly string[];
  placeholder?: string;
}) {
  return (
    <div className="min-w-0 space-y-1">
      <Label htmlFor={id} className="text-xs text-muted-foreground">
        {label}
      </Label>
      <Select
        value={value === "" ? ALL : value}
        onValueChange={(v) => onChange(v === ALL ? "" : v)}
      >
        <SelectTrigger id={id} className="w-full min-w-0" size="sm">
          <SelectValue placeholder={placeholder} />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={ALL}>{placeholder}</SelectItem>
          {options.map((option) => (
            <SelectItem key={option} value={option}>
              {option}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}

export function TicketFiltersBar({
  filters,
  onChange,
  onReset,
}: {
  filters: TicketFiltersValue;
  onChange: (patch: Partial<TicketFiltersValue>) => void;
  onReset: () => void;
}) {
  const hasActiveFilters =
    filters.q !== "" ||
    filters.state !== "" ||
    filters.category !== "" ||
    filters.priority !== "" ||
    filters.resolution_type !== "" ||
    filters.processing_status !== "" ||
    filters.sort !== "updated_at_desc";

  return (
    <div className="space-y-3 rounded-lg border border-border bg-card p-3">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="min-w-0 flex-1 space-y-1">
          <Label
            htmlFor="ticket-search"
            className="text-xs text-muted-foreground"
          >
            Search
          </Label>
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-muted-foreground"
              aria-hidden="true"
            />
            <Input
              id="ticket-search"
              type="search"
              value={filters.q}
              onChange={(e) => onChange({ q: e.target.value })}
              placeholder="Search subject, customer, content…"
              className="pl-8"
              aria-label="Search tickets"
            />
          </div>
        </div>
        <div className="min-w-0 space-y-1 sm:w-48">
          <Label
            htmlFor="ticket-sort"
            className="text-xs text-muted-foreground"
          >
            Sort
          </Label>
          <Select
            value={filters.sort}
            onValueChange={(v) =>
              onChange({ sort: v as TicketFiltersValue["sort"] })
            }
          >
            <SelectTrigger id="ticket-sort" className="w-full" size="sm">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="updated_at_desc">
                Last activity · newest
              </SelectItem>
              <SelectItem value="updated_at_asc">
                Last activity · oldest
              </SelectItem>
              <SelectItem value="created_desc">Created · newest</SelectItem>
              <SelectItem value="created_asc">Created · oldest</SelectItem>
              <SelectItem value="priority_desc">Priority · highest</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        <FilterSelect
          id="filter-state"
          label="Status"
          value={filters.state}
          onChange={(v) =>
            onChange({ state: v as TicketFiltersValue["state"] })
          }
          options={TICKET_STATES}
          placeholder="All statuses"
        />
        <FilterSelect
          id="filter-category"
          label="Category"
          value={filters.category}
          onChange={(v) =>
            onChange({ category: v as TicketFiltersValue["category"] })
          }
          options={TICKET_CATEGORIES}
          placeholder="All categories"
        />
        <FilterSelect
          id="filter-priority"
          label="Priority"
          value={filters.priority}
          onChange={(v) =>
            onChange({ priority: v as TicketFiltersValue["priority"] })
          }
          options={TICKET_PRIORITIES}
          placeholder="All priorities"
        />
        <FilterSelect
          id="filter-resolution"
          label="Resolution"
          value={filters.resolution_type}
          onChange={(v) =>
            onChange({
              resolution_type: v as TicketFiltersValue["resolution_type"],
            })
          }
          options={["AI", "Human"]}
          placeholder="All resolutions"
        />
        <FilterSelect
          id="filter-processing"
          label="Processing"
          value={filters.processing_status}
          onChange={(v) =>
            onChange({
              processing_status: v as TicketFiltersValue["processing_status"],
            })
          }
          options={PROCESSING_STATUSES}
          placeholder="All processing"
        />
      </div>

      {hasActiveFilters ? (
        <div className="flex justify-end">
          <Button
            variant="ghost"
            size="xs"
            onClick={() => {
              onReset();
            }}
          >
            <X className="size-3" aria-hidden="true" />
            Clear filters
          </Button>
        </div>
      ) : null}
    </div>
  );
}
