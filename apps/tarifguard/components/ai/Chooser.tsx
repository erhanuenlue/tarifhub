"use client";

import { type KeyboardEvent, useEffect, useRef, useState } from "react";

import { FOCUS, TITLE } from "@/components/ai/Frame";
import { questionTitle } from "@/lib/ai-words";
import { SELECTIONS, type Selection } from "@/lib/evidence";

/** The question as the page's title, and the six prepared questions under it, with the labels of the page «Alle 174 Änderungen». */
export function Chooser({ selection, onChoose, locked }: { selection: Selection; onChoose: (s: Selection) => void; locked: boolean }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const options = () => Array.from(box.current?.querySelectorAll<HTMLElement>("[role=option]") ?? []);

  useEffect(() => {
    if (!open) return;
    (options().find((o) => o.getAttribute("aria-selected") === "true") ?? options()[0])?.focus();
    const away = (e: PointerEvent) => (box.current?.contains(e.target as Node) ? undefined : setOpen(false));
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
  }, [open]);

  function close() {
    setOpen(false);
    button.current?.focus();
  }
  function key(e: KeyboardEvent) {
    if (!open) {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        setOpen(!locked);
      }
      return;
    }
    const all = options();
    const at = all.indexOf(document.activeElement as HTMLElement);
    const to = { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: all.length - 1 }[e.key];
    if (e.key === "Escape" || e.key === "Tab") {
      if (e.key === "Escape") e.preventDefault();
      close();
    } else if (to !== undefined) {
      e.preventDefault();
      all[(to + all.length) % all.length]?.focus();
    }
  }

  return (
    <div ref={box} className="relative" onKeyDown={key}>
      <h1 className={TITLE}>
        <button
          ref={button}
          type="button"
          disabled={locked}
          onClick={() => setOpen((o) => !o)}
          aria-haspopup="listbox"
          aria-expanded={open}
          aria-label={questionTitle(selection.id) + " Andere Frage wählen"}
          data-testid="chooser"
          className={"text-left " + FOCUS}
        >
          {questionTitle(selection.id)}
          <svg aria-hidden viewBox="0 0 20 12" className="ml-3.5 inline h-3 w-5 fill-none stroke-navy align-middle" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
            <path d="M2 2l8 8 8-8" />
          </svg>
        </button>
      </h1>
      {open ? (
        <ul role="listbox" aria-label="Frage" className="absolute left-0 top-full z-20 mt-2 w-max max-w-[calc(100vw-2rem)] rounded-lg border border-line bg-card py-1.5" data-testid="chooser-list">
          {SELECTIONS.map((s) => (
            <li
              key={s.id}
              role="option"
              aria-selected={s.id === selection.id}
              tabIndex={-1}
              onClick={() => {
                onChoose(s);
                close();
              }}
              onKeyDown={(e) => {
                if (e.key !== "Enter" && e.key !== " ") return;
                e.preventDefault();
                onChoose(s);
                close();
              }}
              className={"cursor-pointer px-4 py-2 text-base leading-6 outline-none hover:bg-sky/10 focus:bg-sky/10 " + (s.id === selection.id ? "font-semibold text-navy" : "text-body")}
            >
              {s.label}
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
