"use client";

import { useMemo } from "react";

import { OriginalPlace, SourceDrawer } from "@/components/analyst/SourceViewer";
import { type Anchor, longDate } from "@/lib/analyst";
import { problemTitle, type SourceRef } from "@/lib/evidence";

/**
 * The drawer of the evidence answer: one SourceRef's original at its marked place, through the
 * Change Analyst's own viewer (SourceViewer.tsx). Mode text opens the page with the text and its
 * occurrence marked, mode row the page with the row's terms, mode cells the workbook row with the
 * listed cells marked. The header carries only fixed labels (the source's label, its edition, the
 * document's SHA-256), and a failed request shows only the fixed title of its status.
 */
export function EvidenceSourceViewer({ source, onClose }: { source: SourceRef; onClose: () => void }) {
  const anchor = useMemo(() => toAnchor(source), [source]);
  const header = (
    <>
      <h2 className="text-base font-semibold text-navy" data-testid="viewer-label">
        {source.label}, Fassung {longDate(source.edition)}
      </h2>
      <p className="font-mono text-xs text-muted" title={source.document_sha256}>
        SHA-256 {source.document_sha256.slice(0, 16)}…
      </p>
    </>
  );
  return (
    <SourceDrawer header={header} onClose={onClose}>
      <OriginalPlace
        anchor={anchor}
        errors={problemTitle}
        marks={source.mode === "cells" ? source.cells : undefined}
        official={source.mode === "cells" ? source.bag_url : undefined}
      />
    </SourceDrawer>
  );
}

/** The viewer's anchor of a source: what to open and what to mark, nothing else. */
export function toAnchor(source: SourceRef): Anchor {
  return {
    position: source.position ?? "",
    claim: source.kind,
    role: source.kind,
    edition: source.edition,
    document_sha256: source.document_sha256,
    kind: source.kind,
    page: source.page,
    mode: source.mode,
    find: source.find,
    status: null,
    stated: null,
    text: null,
    bag_url: source.bag_url,
    occurrence: source.mode === "text" ? source.occurrence : null,
  };
}
