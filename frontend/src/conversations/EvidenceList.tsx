import { BookOpen, FileText } from "lucide-react";

import type { EvidenceReference } from "@/api/contracts";
import { Badge } from "@/components/ui/badge";

export function EvidenceList({ evidence }: { evidence: EvidenceReference[] }) {
  if (evidence.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        No knowledge base references were selected for this ticket.
      </p>
    );
  }

  return (
    <ul className="space-y-2">
      {evidence.map((ref) => (
        <li
          key={ref.chunk_id}
          className="rounded-md border border-border bg-muted/30 p-3"
        >
          <div className="flex items-start gap-2">
            <FileText
              className="mt-0.5 size-3.5 shrink-0 text-muted-foreground"
              aria-hidden="true"
            />
            <div className="min-w-0 flex-1 space-y-1">
              <p className="truncate text-sm font-medium">
                {ref.document_title ?? ref.source_document_id}
              </p>
              <div className="flex flex-wrap items-center gap-1.5">
                <Badge variant="outline" className="font-mono text-[11px]">
                  {ref.source_document_id}
                </Badge>
                {ref.section ? (
                  <span className="truncate text-xs text-muted-foreground">
                    {ref.section}
                  </span>
                ) : null}
              </div>
              {ref.snippet ? (
                <p className="line-clamp-3 text-xs leading-relaxed text-muted-foreground">
                  {ref.snippet}
                </p>
              ) : null}
              <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-muted-foreground">
                {ref.document_version ? (
                  <span>v{ref.document_version}</span>
                ) : null}
                {ref.rank != null ? <span>rank {ref.rank}</span> : null}
                {ref.retrieval_method ? (
                  <span>{ref.retrieval_method}</span>
                ) : null}
                <span className="truncate font-mono" title={ref.chunk_id}>
                  {ref.chunk_id}
                </span>
              </div>
            </div>
          </div>
        </li>
      ))}
    </ul>
  );
}

export function EvidenceSection({
  evidence,
}: {
  evidence: EvidenceReference[];
}) {
  return (
    <section
      aria-label="Retrieved knowledge base references"
      className="space-y-2"
    >
      <div className="flex items-center gap-2">
        <BookOpen
          className="size-3.5 text-muted-foreground"
          aria-hidden="true"
        />
        <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          Knowledge base references
        </h3>
      </div>
      <EvidenceList evidence={evidence} />
    </section>
  );
}
