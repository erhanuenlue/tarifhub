"use client";

/**
 * A second position of the same stored comparison for the agent's question: a change that the
 * commentary explains together with another (4700.00 and 1368.00, 1012.00 and 1745.00) is asked
 * about as a pair. The field takes a BAG code of the comparison; the page then loads that
 * position's brief, and the question, the official lines and the anchors name both positions.
 */
export function AskWith({
  codes,
  value,
  onChange,
  loaded,
  problem,
}: {
  /** The positions of the comparison that can be added (the open one is not among them). */
  codes: string[];
  value: string;
  onChange: (value: string) => void;
  /** The code whose brief is loaded and asked about with the open position. */
  loaded: string | null;
  problem: string | null;
}) {
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm" data-testid="ask-with">
      <label htmlFor="ask-with-input" className="text-body">
        Zusammen fragen mit
      </label>
      <input
        id="ask-with-input"
        data-testid="ask-with-input"
        list="ask-with-codes"
        value={value}
        onChange={(event) => onChange(event.target.value.trim())}
        placeholder="Position, z. B. 1368.00"
        className="w-40 rounded border border-line bg-card px-2 py-1 font-mono text-sm text-body outline-none focus:border-sky"
      />
      <datalist id="ask-with-codes">
        {codes.map((code) => (
          <option key={code} value={code} />
        ))}
      </datalist>
      {loaded ? (
        <span className="text-muted" data-testid="ask-with-loaded">
          Brief von {loaded} geladen: die Frage nennt beide Positionen.
        </span>
      ) : null}
      {problem ? (
        <span className="text-warning" data-testid="ask-with-problem">
          {problem}
        </span>
      ) : null}
    </div>
  );
}
