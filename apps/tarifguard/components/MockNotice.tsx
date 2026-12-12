"use client";

import { useEffect, useState } from "react";

/**
 * The notice that the console shows mock data (issue #136). It appears only when the Change
 * Analyst API's health answer carries `mock: true`, the signal tests/mock-analyst.mjs sends and
 * the real API never does; the console does not guess it from the data it shows. `npm run
 * dev:mock` starts that mock together with the mock serving API, so the notice stands for both.
 */
export function MockNotice() {
  const [mock, setMock] = useState(false);

  useEffect(() => {
    let live = true;
    fetch("/api/analyst/health", { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : null))
      .then((body: { mock?: unknown } | null) => {
        if (live) setMock(body?.mock === true);
      })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, []);

  if (!mock) return null;
  return (
    <div className="border-b border-line bg-warning/10" role="status" data-testid="mock-notice">
      <p className="mx-auto max-w-5xl px-4 py-2 text-sm text-body">
        <span className="font-semibold text-warning">Mock-Modus:</span> Diese Konsole zeigt Mock-Daten
        (Fixtures der Tests, keine Live-Dienste). Antworten des Agenten sind gespeicherte Läufe, die
        wiedergegeben werden, nicht neu erzeugt.
      </p>
    </div>
  );
}
