import { readFileSync } from "node:fs";
import path from "node:path";

import { fireEvent, render, screen } from "@testing-library/react";

import { AgentPanel } from "@/components/analyst/AgentPanel";
import type { Anchor, PositionBrief } from "@/lib/analyst";

/** A console fixture of the mock Analyst API (tests/fixtures). */
export const fixture = (name: string) =>
  JSON.parse(readFileSync(path.join(process.cwd(), "tests/fixtures", name + ".json"), "utf8"));

type Stored = { item: PositionBrief; anchors: Anchor[] };
export const POSITIONS: Record<string, Stored> = fixture("analyst-comparison").positions;

/** Renders the agent panel over `code`'s brief and asks for an answer, which is `run`. */
export async function answered(
  run: unknown,
  { code = "4700.00", recorded = 0, stored = POSITIONS[code] }: { code?: string; recorded?: number; stored?: Stored } = {},
) {
  vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, json: async () => run })));
  const onOpen = vi.fn();
  render(
    <AgentPanel positions={[code]} from="2026-01-01" to="2026-07-01" recorded={recorded} items={[stored.item]} anchors={stored.anchors} onOpen={onOpen} />,
  );
  fireEvent.click(screen.getByTestId("agent-start"));
  return { run: await screen.findByTestId("agent-run"), onOpen };
}

export const texts = (id: string) => screen.queryAllByTestId(id).map((e) => e.textContent ?? "");
