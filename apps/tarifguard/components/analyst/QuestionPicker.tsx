"use client";

import { useMemo, useState } from "react";

import { Sources } from "@/components/analyst/EvidenceAnswerView";
import { NumberLookup } from "@/components/analyst/NumberLookup";
import { BAG_CODE, type QuestionList, searchQuestions, shortDesignation, type SourceRef } from "@/lib/evidence";
import type { ListCheck } from "@/lib/list-check";

/**
 * Below the six prepared questions: every changed position of the stored comparison, searched by number or
 * designation and grouped by what changed (evidence_questions.py). The list is the server's; nothing here names a
 * position. A native list box, so that keyboard, screen reader and phone work as the browser has it; Enter in
 * the search takes the position when only one is left or the number is written out. The note says why one
 * position is not in the list: it stands under it, and in its place when the search names that position. When the search is exactly
 * one other position number that is not in the list, what the official files say of it stands below the count (NumberLookup).
 */
export function QuestionPicker({
  list,
  picked,
  onPick,
  onOpen,
  lookUp,
}: {
  list: QuestionList;
  picked: string | null;
  onPick: (position: string) => void;
  onOpen: (source: SourceRef) => void;
  lookUp: (position: string) => Promise<ListCheck>;
}) {
  const [search, setSearch] = useState("");
  const groups = useMemo(() => searchQuestions(list, search), [list, search]);
  const hits = groups.flatMap((g) => g.positions);
  const wanted = search.trim();
  const { note } = list;
  const noteOnly = hits.length === 0 && note !== null && wanted !== "" && note.position.includes(wanted);
  const listed = useMemo(() => new Set(list.groups.flatMap((g) => g.positions.map((p) => p.code))), [list]);
  const unlisted = BAG_CODE.test(wanted) && !listed.has(wanted) && wanted !== note?.position;
  const shown = note ? (
    <div className="space-y-2 rounded-md bg-bg px-3 py-2 text-sm text-body" data-testid="picker-note" data-position={note.position}>
      <p>{note.text}</p>
      <Sources sources={note.sources} live onOpen={onOpen} />
    </div>
  ) : null;
  return (
    <fieldset className="min-w-0 space-y-2 text-sm" data-testid="picker">
      <legend className="block text-xs font-medium text-muted">Oder eine der {list.count} geänderten Positionen</legend>
      <label className="block space-y-1">
        <span className="block text-xs text-body">Nummer oder Bezeichnung suchen</span>
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          onKeyDown={(e) => {
            if (e.key !== "Enter") return;
            e.preventDefault(); // the search never asks the question that stands above
            const only = hits.length === 1 ? hits[0] : hits.find((p) => p.code === wanted);
            if (only) onPick(only.code);
          }}
          data-testid="picker-search"
          className="w-full rounded-md border border-line bg-card px-2 py-1.5 text-navy"
        />
      </label>
      <p className="text-xs text-muted" role="status" data-testid="picker-count">
        {hits.length === list.count ? `${list.count} Positionen` : `${hits.length} von ${list.count} Positionen`}
      </p>
      {unlisted ? <NumberLookup key={wanted} position={wanted} lookUp={lookUp} onOpen={onOpen} /> : null}
      {noteOnly ? (
        shown
      ) : (
        <>
          {hits.length ? (
            <select
              size={8}
              // nothing is chosen until the reader chooses it: the browser would take the first position
              value={hits.some((p) => p.code === picked) ? picked! : ""}
              onChange={(e) => onPick(e.target.value)}
              aria-label="Geänderte Position"
              data-testid="picker-list"
              className="w-full min-w-0 rounded-md border border-line bg-card px-2 py-1.5 text-navy"
            >
              <option value="" hidden />
              {groups.map((g) => (
                <optgroup key={g.label} label={`${g.label} (${g.positions.length})`}>
                  {g.positions.map((p) => (
                    <option key={p.code} value={p.code}>
                      {p.code} {shortDesignation(p.designation)}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
          ) : (
            <p className="text-sm text-body" data-testid="picker-empty">
              Keine der {list.count} geänderten Positionen passt zu «{wanted}».
            </p>
          )}
          {shown}
        </>
      )}
    </fieldset>
  );
}
