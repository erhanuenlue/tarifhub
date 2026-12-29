/** What GET /api/v1/health says of the model behind the page: read from the server's settings, no key and no call. The console's
 * mock says `mock: true`, which the real API never does. */
export interface Health {
  mock: boolean;
  route: string | null;
  model: string | null;
  configured: boolean;
}

export function parseHealth(raw: unknown): Health | null {
  if (!raw || typeof raw !== "object") return null;
  const body = raw as Record<string, unknown>;
  if (body.status !== "ok") return null;
  const text = (v: unknown) => (typeof v === "string" ? v : null);
  return { mock: body.mock === true, route: text(body.route), model: text(body.model), configured: body.configured === true && body.mock !== true };
}
