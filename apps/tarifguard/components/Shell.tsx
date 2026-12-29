"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { MockNotice } from "@/components/MockNotice";
import { NavBar } from "@/components/NavBar";

/** The page that brings its own header in place of the navigation bar (components/ai/Frame.tsx). */
const OWN_HEADER = "/change-analyst";

/** What stands around a page: the navigation bar and the notice of the mock. */
export function Shell({ children }: { children: ReactNode }) {
  if (usePathname() === OWN_HEADER)
    return (
      <>
        <MockNotice />
        {children}
      </>
    );
  return (
    <>
      <NavBar />
      <MockNotice />
      <main className="mx-auto max-w-5xl px-4 py-8">{children}</main>
    </>
  );
}
