import { useEffect, useState } from "react";

import { Sources } from "@/components/analyst/EvidenceAnswerView";
import { ListNotices } from "@/components/analyst/ListNotices";
import type { SourceRef } from "@/lib/evidence";
import { type ListCheck, lookingUp, STATUS_SCOPE, statusSentence, UNCHANGED } from "@/lib/list-check";

/**
 * What the four official files say of one position number that is not among the changed ones: unchanged, with its tariff and its
 * places, or in none of them. The server proves it (tools/commentary_rag/list_check.py, status). Where the two files of the later
 * edition differ, the notice stands with it as below an answer, whatever the earlier edition proves. Where no sentence is confirmed, a request that failed included, the
 * place stays empty: the page never guesses. Mount it with the number as its key, so that a late response of another one is dropped.
 */
export function NumberLookup({
  position,
  lookUp,
  onOpen,
}: {
  position: string;
  lookUp: (position: string) => Promise<ListCheck>;
  onOpen: (source: SourceRef) => void;
}) {
  const [check, setCheck] = useState<ListCheck | null>(null);
  useEffect(() => {
    let live = true;
    void lookUp(position).then((found) => {
      if (live) setCheck(found);
    });
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- one request per number, whatever the page draws again
  }, [position]);

  const status = check?.status.find((s) => s.position === position);
  const says = check ? status && statusSentence(check, status) : lookingUp(position);
  const differs = check?.positions.some((p) => p.position === position && p.columns.length > 0);
  return (
    <div
      className={says ? "space-y-2 rounded-md bg-bg px-3 py-2 text-sm text-body" : undefined}
      data-testid="list-status"
      data-position={position}
      data-state={check ? (status?.state ?? "") : "open"}
    >
      <p role="status">{says}</p>
      {status?.state === UNCHANGED ? (
        <>
          <p className="text-xs">{STATUS_SCOPE}</p>
          <Sources sources={status.sources} live onOpen={onOpen} />
        </>
      ) : null}
      {check && differs ? <ListNotices check={check} onOpen={onOpen} /> : null}
    </div>
  );
}
