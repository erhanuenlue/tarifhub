import { readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";

import { render, screen } from "@testing-library/react";
import { vi } from "vitest";

import { BASE_MARK, NavBar, pageOrigin, PROJECT_MARK } from "@/components/NavBar";

const where = vi.hoisted(() => ({ path: "/" }));
vi.mock("next/navigation", () => ({ usePathname: () => where.path }));

/**
 * Part B of the stored-runs ticket (checklist X-06, Z-38): every page of the console says where it
 * comes from, in one plain line under the navigation: the inherited base (commit 530f850, whose
 * apps/tarifguard/app/ held the pages listed in BASE below) or the project work (the Change Analyst
 * and every page under it). The repository is copied to the university: no page, component or lib
 * names the course the base came from, in any spelling.
 */
const APP = path.join(process.cwd(), "app");
/** `git ls-tree -r --name-only 530f850 -- apps/tarifguard/app`, its pages. */
const BASE = ["page.tsx", "search/page.tsx", "review/page.tsx", "explain/page.tsx", "coding-check/page.tsx", "tariffs/[system]/[code]/page.tsx"];

function pages(dir: string, prefix = ""): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = path.join(dir, name);
    if (statSync(full).isDirectory()) return name === "api" ? [] : pages(full, prefix + name + "/");
    return name === "page.tsx" ? [prefix + name] : [];
  });
}

/** A page file's path in the browser, its dynamic segments filled with an example. */
const route = (file: string) =>
  "/" + file.replace(/(^|\/)page\.tsx$/, "").replace(/\[system\]/, "SL").replace(/\[code\]/, "1012.00").replace(/\[cell\]/, "P01");

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = path.join(dir, name);
    if (statSync(full).isDirectory()) return sources(full);
    return /\.(ts|tsx)$/.test(name) ? [full] : [];
  });
}

describe("where a page comes from", () => {
  const all = pages(APP);

  it("every page of the console carries a mark", () => {
    expect(all.length).toBeGreaterThan(BASE.length);
    for (const file of all) expect(pageOrigin(route(file)), file).not.toBeNull();
  });

  it("the pages of commit 530f850 are the inherited base, every other page is project work", () => {
    for (const file of all) {
      expect(pageOrigin(route(file)), file).toBe(BASE.includes(file) ? "base" : "project");
    }
    expect(all.filter((f) => !BASE.includes(f)).every((f) => f.startsWith("change-analyst/"))).toBe(true);
  });

  it.each([
    ["/", BASE_MARK],
    ["/search", BASE_MARK],
    ["/tariffs/SL/1012.00", BASE_MARK],
    ["/change-analyst", PROJECT_MARK],
    ["/change-analyst/gespeichert/P04", PROJECT_MARK],
    ["/change-analyst/vergleichsarm", PROJECT_MARK],
  ])("the navigation on %s says %s", (pathname, mark) => {
    where.path = pathname;
    render(<NavBar />);
    expect(screen.getByTestId("page-origin")).toHaveTextContent(mark);
  });

  it("the marks are the two plain labels", () => {
    expect(BASE_MARK).toBe("übernommene Basis (Commit 530f850)");
    expect(PROJECT_MARK).toBe("Projektarbeit");
  });
});

describe("no text names the course the base came from", () => {
  const COURSE = [/ai[-\s]?assisted/i, /assisted[-\s]+software/i, /software[-\s]?engineering/i, /\bAISE\b/, /\bAI-SE\b/i];

  it("in any page, component or lib of the console", () => {
    const files = ["app", "components", "lib"].flatMap((dir) => sources(path.join(process.cwd(), dir)));
    expect(files.length).toBeGreaterThan(20);
    for (const file of files) {
      const text = readFileSync(file, "utf8");
      for (const pattern of COURSE) expect(pattern.test(text), `${path.relative(process.cwd(), file)}: ${pattern}`).toBe(false);
    }
  });

  it("the check finds a spelling it looks for", () => {
    for (const probe of ["CAS AI-Assisted Software Engineering", "ai assisted", "Software Engineering"]) {
      expect(COURSE.some((p) => p.test(probe))).toBe(true);
    }
    expect(COURSE.some((p) => p.test("metadata.ai_assisted"))).toBe(false); // a record field, not the course
  });
});
