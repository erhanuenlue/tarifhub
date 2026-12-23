"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

/**
 * Top navigation, shared by every screen. Carries the single brand logo (the tarifhub
 * wordmark appears exactly once per surface, here) plus the TarifGuard sub-brand
 * wayfinding accent (the Guard shield). The four console surfaces are linked here.
 *
 * Under the links one plain line marks where the page on screen comes from: the inherited base that
 * this project starts from (commit 530f850), or the project work (the Change Analyst and its pages).
 */
const LINKS = [
  { href: "/search", label: "Search" },
  { href: "/review", label: "Review" },
  { href: "/explain", label: "Explain" },
  { href: "/coding-check", label: "Coding check" },
  { href: "/change-analyst", label: "Change Analyst" },
];

/** The two marks of where a page comes from (checklist X-06, Z-38). */
export const BASE_MARK = "übernommene Basis (Commit 530f850)";
export const PROJECT_MARK = "Projektarbeit";

/** The pages of the inherited base, as commit 530f850 holds them under apps/tarifguard/app/. */
const BASE_PAGES = ["/", "/search", "/review", "/explain", "/coding-check"];

/** Where the page at a path comes from, or null for a path that is no page of the console. */
export function pageOrigin(pathname: string): "base" | "project" | null {
  if (pathname === "/change-analyst" || pathname.startsWith("/change-analyst/")) return "project";
  if (BASE_PAGES.includes(pathname) || /^\/tariffs\/[^/]+\/[^/]+$/.test(pathname)) return "base";
  return null;
}

export function NavBar() {
  const pathname = usePathname() ?? "";
  const origin = pageOrigin(pathname);
  return (
    <header className="border-b border-line bg-card">
      <nav className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-4 py-3">
        <Link href="/" className="flex items-center gap-3" aria-label="TarifGuard Console — home">
          {/* eslint-disable-next-line @next/next/no-img-element -- brand SVG, rendered verbatim */}
          <img src="/logo-primary.svg" alt="tarifhub" className="h-7 w-auto" />
          <span className="hidden items-center gap-1.5 border-l border-line pl-3 sm:flex">
            {/* eslint-disable-next-line @next/next/no-img-element -- Guard wayfinding mark */}
            <img src="/tarifguard-mark.svg" alt="" className="h-5 w-5" />
            <span className="text-sm font-semibold text-navy">TarifGuard Console</span>
          </span>
        </Link>
        <ul className="flex flex-wrap items-center gap-1 text-sm sm:flex-nowrap">
          {LINKS.map((link) => {
            const active = pathname === link.href || pathname.startsWith(`${link.href}/`);
            return (
              <li key={link.href}>
                <Link
                  href={link.href}
                  aria-current={active ? "page" : undefined}
                  className={`rounded px-3 py-1.5 transition ${
                    active
                      ? "bg-navy/5 font-medium text-navy"
                      : "text-body hover:bg-bg hover:text-navy"
                  }`}
                >
                  {link.label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
      {origin ? (
        <p className="mx-auto max-w-5xl px-4 pb-2 text-xs text-muted" data-testid="page-origin" data-origin={origin}>
          {origin === "base" ? BASE_MARK : PROJECT_MARK}
        </p>
      ) : null}
    </header>
  );
}
