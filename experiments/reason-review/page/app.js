"use strict";
/* The page draws saved states of the flow and nothing else: from stored.js when it is opened as a file or a stored run is
   replayed, from the small server while a run is live. Every movement is a step that happened. */

const { cases, runs, instructions, results } = window.STORED;
const START = "A09";
const server = { live: false, critic: false };
const still = matchMedia("(prefers-reduced-motion: reduce)");
const main = document.getElementById("inhalt");

const h = (tag, given = {}, ...children) => {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(given)) {
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else if (value !== false && value != null) node.setAttribute(name, value === true ? "" : value);
  }
  node.append(...children.flat(9).filter((c) => c != null && c !== false));
  return node;
};
const nr = (sid) => sid.slice(1);
const und = (list) => (list.length < 2 ? list.join("") : `${list.slice(0, -1).join(", ")} und ${list.at(-1)}`);
const saetze = (sids) => (sids.length ? `Satz ${und(sids.map(nr))}` : "keinen Satz");
const sekunden = (s) => `${s.toFixed(1)} s`;
const tausend = (n) => String(n).replace(/\B(?=(\d{3})+$)/g, "’");
const uhr = (at) => new Date(at * 1000).toLocaleTimeString("de-CH", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
const datum = (at) => new Date(at * 1000).toLocaleDateString("de-CH", { day: "numeric", month: "long", year: "numeric" });
const MODELL = { "qwen3:4b-instruct-2507-q4_K_M": "klein, auf diesem Computer", "claude-sonnet-5-6": "gross, bei Anthropic" };

/* The official wording stays as it is; this line beside it is ours. */
const EINFACH = {
  A01: "Eine neue Laboranalyse kommt auf die Liste der bezahlten Analysen.",
  A02: "Zwei Analysen dürfen neu nicht mehr zusammen verrechnet werden.",
  A03: "Eine weitere Kombination von Analysen darf neu nicht mehr zusammen verrechnet werden.",
  A04: "Eine Analyse darf für einen bestimmten Zweck neu nicht mehr verrechnet werden.",
  A05: "132 Analysen verweisen neu auf eine jüngere Fachempfehlung.",
  A06: "Zehn Analysen werden günstiger.",
  A07: "Für zwei Zuschläge sinkt der Höchstwert pro Tag.",
  A08: "Ein französisches Wort wird durch das deutsche ersetzt.",
  A09: "25 Analysen verweisen neu auf eine andere Gesetzesnummer.",
  A10: "Ein doppeltes Wort fällt weg.",
};

/* ---------- words for one state ---------- */

function warum(v) {
  if (v.urteil === "unlesbar") return "Seine Antwort war zweimal nicht lesbar. Der Satz bleibt offen.";
  if (v.urteil === "unklar") return "Der Text gibt es nicht klar her. Der Satz bleibt offen.";
  if (v.urteil === "bleibt") return "Der Satz gehört zur Änderung und sagt, warum.";
  if (v.trifft_zu !== "ja") return `Der Satz gehört nicht zu dieser Änderung. Er spricht von: ${v.gilt_fuer}.`;
  return "Der Satz sagt nicht, warum es die Änderung gibt.";
}
const URTEIL = { bleibt: "bleibt", weg: "gestrichen", unklar: "offen", unlesbar: "offen" };

function geschehen(state, waiting) {
  if (!state) return "Der Lauf beginnt beim Leser.";
  if (state.decision) return `Du hast den Grund ${state.decision.urteil}. Der Lauf ist zu Ende.`;
  const last = state.path?.at(-1);
  const next = waiting ? " Der Leser wartet auf das lokale Modell." : "";
  if (!last) return `Der Leser liest den Abschnitt.${next}`;
  if (state.halt) {
    if (!state.result.readable && !state.marked) return "Die Antwort des Lesers war zweimal nicht lesbar. Jetzt entscheidest du.";
    if (!state.marked.length) return `${state.round === 2 ? "Auch beim zweiten Blick markiert der Leser keinen Satz." : "Der Leser hat keinen Satz als Grund markiert."} Jetzt entscheidest du.`;
    return `${critic(state) ?? `Der Leser hält ${saetze(state.marked)} für den Grund. Der Gegenleser ist aus.`} Jetzt entscheidest du.`;
  }
  if (last.step === "reader") return "Der Leser hat geantwortet. Der Code prüft jetzt seine Antwort.";
  if (last.step === "code") {
    if (last.problem) return `Die Antwort des Lesers ist nicht lesbar: Er ${last.problem}. Er wird noch einmal gefragt.`;
    return `Die Antwort ist vollständig. Der Leser hält ${saetze(state.marked)} für den Grund.${state.marked.length ? " Der Gegenleser prüft jetzt nach." : ""}`;
  }
  return critic(state) + (state.next === "reader" ? " Kein Satz ist übrig. Der Leser schaut noch einmal hin." : "") + next;
}
const critic = (state) => {
  const v = state.verdicts?.at(-1);
  if (!v) return null;
  const tat = { bleibt: "lässt", weg: "streicht", unklar: "lässt", unlesbar: "lässt" }[v.urteil];
  return `Der Gegenleser ${tat} Satz ${nr(v.sid)}${{ bleibt: " stehen", unklar: " offen", unlesbar: " offen" }[v.urteil] ?? ""}. ${warum(v)}`;
};

/* ---------- pieces ---------- */

function aenderung(fall) {
  return h("div", { class: "block" },
    h("p", { class: "klein" }, "Die Änderung"),
    h("h3", {}, fall.title),
    h("p", {}, h("strong", {}, "In einfachen Worten: "), EINFACH[fall.id]),
    h("p", {}, h("strong", {}, "Amtlich: "), fall.change),
    h("p", { class: "klein" }, `Betrifft: ${fall.positions}. Gültig ab ${fall.valid_from}.`));
}

function abschnitt(fall, state) {
  const seite = fall.sentences[0].page;
  const verdicts = new Map((state?.verdicts ?? []).map((v) => [v.sid, v]));
  const marked = new Set(state?.marked ?? []);
  return h("div", { class: "block" },
    h("div", { class: "titelzeile" },
      h("h3", {}, "Was das BAG dazu schreibt"),
      h("a", { class: "klein", href: `${fall.source_url}#page=${seite}`, target: "_blank", rel: "noopener" }, `Seite ${seite} im Original (PDF)`)),
    h("p", { class: "klein" }, `Abschnitt ${fall.section}: ${fall.section_title}`),
    h("ol", { class: "saetze" }, fall.sentences.map((s) => {
      const v = verdicts.get(s.sid);
      const art = v ? { bleibt: "bleibt", weg: "weg" }[v.urteil] ?? "offen" : marked.has(s.sid) ? "marke-leser" : null;
      return h("li", { class: art },
        h("span", { class: "nr" }, nr(s.sid)),
        h("span", { class: "satz" }, s.text),
        (v || marked.has(s.sid)) && h("span", { class: "notiz" },
          h("b", {}, "Leser: "), "Das ist der Grund.",
          v && [h("br"), h("b", {}, `Gegenleser: ${URTEIL[v.urteil]}. `), warum(v)]));
    })));
}

function weg(state, running, waiting) {
  const calls = state?.calls ?? [];
  const summe = (role) => calls.filter((c) => c.role === role).reduce((sum, c) => sum + c.seconds, 0);
  const did = (step) => (state?.path ?? []).filter((p) => p.step === step).length;
  const now = running ? (state?.next ?? "reader") : null;
  const pending = (state?.marked ?? []).length;
  const zeile = (step, name, art, was, fertig) =>
    h("li", { class: `${art}${now === step && !state?.halt ? " laeuft" : ""}` },
      h("div", {}, h("b", {}, name), h("span", {}, was)),
      h("span", {}, step === "person" ? (state?.decision ? "entschieden" : state?.halt ? "wartet auf dich" : "")
        : now === step ? (waiting ? "wartet auf das lokale Modell" : "läuft") : did(step) ? fertig : ""));
  const aus = state && !state.switches.critic;
  return h("div", {},
    h("h3", {}, "Wer gerade arbeitet"),
    h("ol", { class: "weg-liste" },
      zeile("reader", state?.round === 2 ? "Leser, zweiter Blick" : "Leser", "modell", "Sprachmodell, sucht den Grund", sekunden(summe("reader"))),
      zeile("code", "Code-Prüfung", "code", "Code, prüft jede Satznummer", "fertig"),
      zeile("critic", "Gegenleser", "modell", aus ? "aus, es ist kein Schlüssel gesetzt" : "Sprachmodell, kann nur streichen",
        pending || did("critic") ? sekunden(summe("critic")) : ""),
      zeile("person", "Du", "mensch", "Mensch, hat das letzte Wort", "")),
    h("p", { class: "klein fuss" }, "Gestrichelt ist ein Sprachmodell, gefüllt ist Code. Bleibt kein Satz übrig, liest der Leser höchstens ein zweites Mal."));
}

function wahl(fall, state, decide) {
  if (!state?.halt && !state?.decision) return null;
  const text = Object.fromEntries(fall.sentences.map((s) => [s.sid, s.text]));
  const r = state.result;
  const teil = (titel, zeilen) => zeilen.length ? [h("dt", {}, titel), zeilen] : [];
  return h("section", { class: "wahl", "aria-label": "Du entscheidest" },
    h("h3", {}, state.decision ? "Du hast entschieden" : "Du entscheidest"),
    h("dl", {},
      r.shown.length ? teil("Bleibt als Grund", r.shown.map((sid) => h("dd", { class: "kurz" }, `Satz ${nr(sid)}: ${text[sid]}`)))
        : [h("dt", {}, "Kein Satz bleibt als Grund")],
      teil("Gestrichen", r.struck.map((v) => h("dd", {}, `Satz ${nr(v.sid)}: ${warum(v)}`))),
      teil("Offen", r.open.map((v) => h("dd", {}, `Satz ${nr(v.sid)}: ${warum(v)}`)))),
    state.decision ? h("p", { class: "block" }, h("b", {}, `${state.decision.urteil}, `), `${uhr(state.decision.at)} Uhr`)
      : [h("div", { class: "knoepfe" },
          h("button", { class: "haupt", disabled: !decide, onclick: () => decide("bestätigt") }, r.shown.length ? "Grund bestätigen" : "Kein Grund: bestätigen"),
          h("button", { disabled: !decide, onclick: () => decide("abgelehnt") }, "Ablehnen")),
        !decide && h("p", { class: "klein fuss" }, "Dieser Lauf ist gespeichert und wartet noch auf einen Menschen. Entscheiden kannst du nur, wenn die Seite live läuft.")]);
}

function kosten(state) {
  const je = new Map();
  for (const c of state?.calls ?? []) {
    const key = `${c.role} ${c.model}`;
    const sum = je.get(key) ?? { role: c.role, model: c.model, seconds: 0, tokens: 0, usd: 0, n: 0 };
    je.set(key, { ...sum, seconds: sum.seconds + c.seconds, tokens: sum.tokens + c.input_tokens + c.output_tokens, usd: sum.usd + c.cost_usd, n: sum.n + 1 });
  }
  if (!je.size) return null;
  return h("div", { class: "block" },
    h("h3", {}, "Was es brauchte"),
    h("ul", { class: "kosten" }, [...je.values()].map((s) => h("li", { "data-role": s.role },
      h("b", {}, s.role === "reader" ? "Leser" : "Gegenleser"), `, ${MODELL[s.model] ?? "Modell"}`, h("br"), h("span", { class: "wert" }, s.model),
      h("div", { class: "zahlen wert" }, h("span", {}, sekunden(s.seconds)), h("span", {}, `${tausend(s.tokens)} Tokens`), h("span", {}, `USD ${s.usd ? s.usd.toFixed(4) : 0}`))))),
    h("p", { class: "klein fuss" }, "Tokens sind die Textstücke, die ein Modell liest und schreibt."));
}

const herkunft = (run) => run
  ? h("span", { class: "herkunft" }, `gespeichert, ${datum(run.recorded)}, Dauer ${sekunden(run.seconds)}`)
  : server.live ? h("span", { class: "herkunft live" }, "live") : h("span", { class: "herkunft" }, "keine Aufnahme gespeichert");

/* ---------- where the states come from ---------- */

async function api(path, body) {
  const answer = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  const data = await answer.json();
  if (!answer.ok) throw new Error(data.error);
  return data;
}

let timer = null;
const later = (work, ms) => { clearTimeout(timer); timer = setTimeout(work, ms); };

/** One view over a run. `draw(now)` gets the state, whether a step is running, and the ways to act. */
function spieler(draw, { pause }) {
  const now = { change: START, run: null, at: -1, live: null, playing: false, sending: false, error: null };
  const find = () => aufnahme(now.change, pause);
  const show = () => draw(now, act);
  const act = {
    choose(change) { clearTimeout(timer); Object.assign(now, { change, run: null, at: -1, live: null, playing: false, error: null }); now.run = server.live ? null : find(); show(); },
    end: () => (pause ? zeilen(now.run).length : now.run.steps.length) - 1,
    async start() {
      now.error = null;
      if (!server.live) {
        if (still.matches) { now.at = act.end(); return show(); }
        Object.assign(now, { at: 0, playing: true }); show(); return later(act.tick, 1600);
      }
      await act.send("/api/runs", { change: now.change, pause });
    },
    tick() {
      if (!now.playing) return;
      now.at += 1;
      if (now.at >= act.end()) now.playing = false;
      show();
      if (now.playing) later(act.tick, 2200);
    },
    step(by) { clearTimeout(timer); now.playing = false; now.at = Math.max(-1, Math.min(act.end(), now.at + by)); show(); },
    async send(path, body) {  // until the answer is there nothing else can be chosen or sent
      now.sending = true; show();
      try { now.live = await api(path, body); now.error = null; } catch (error) { now.error = error.message; }
      now.sending = false; show(); act.poll();
    },
    async poll() {
      if (!now.live?.alive) return;
      later(async () => {
        const run = now.live.run;
        try { const got = await api(`/api/runs/${run}`); if (now.live?.run !== run) return; now.live = got; } catch { now.error = "Der Server antwortet nicht mehr."; }
        show(); if (!now.error) act.poll();
      }, 400);
    },
  };
  // start with a change that has a recording of this kind
  act.choose(server.live || aufnahme(START, pause) ? START : runs.find((r) => aufnahme(r.change, pause))?.change ?? START);
}

/** The stored run of a change: one that was killed in between, or one that was not. */
const aufnahme = (change, killed) => runs.find((r) => r.change === change && r.events.some((e) => e.what === "killed") === killed) ?? null;

function leiste(now, act, startText, pause) {
  const vorhanden = (id) => server.live || aufnahme(id, pause);
  const busy = now.sending || now.live?.alive;
  return h("div", { class: "leiste" },
    h("select", { "aria-label": "Änderung wählen", onchange: (e) => act.choose(e.target.value), disabled: busy },
      Object.values(cases).filter((c) => vorhanden(c.id)).map((c) => h("option", { value: c.id, selected: c.id === now.change }, c.title))),
    h("button", { class: "haupt", id: "start", onclick: act.start, disabled: busy || now.playing || !(now.run || server.live) }, startText),
    now.run && [
      h("button", { onclick: () => act.step(-1), disabled: now.at < 0 }, "Zurück"),
      h("button", { onclick: () => act.step(1), disabled: now.at >= act.end() }, "Weiter")],
    herkunft(now.run));
}

/* ---------- 1. The flow ---------- */

function ablauf() {
  spieler((now, act) => {
    const fall = cases[now.change];
    const state = now.run ? now.run.steps[now.at] : now.live?.state;
    const running = now.run ? now.at >= 0 && now.at < act.end() : now.live?.alive;
    const begun = now.run ? now.at >= 0 : now.live;
    const fehler = now.error ?? (now.live?.failed ? "Der Lauf ist abgebrochen. Mit «Weiter» geht er vom letzten gespeicherten Schritt aus weiter." : null);
    const decide = now.live && !now.live.alive && !now.sending ? (urteil) => act.send(`/api/runs/${now.live.run}/decide`, { urteil }) : null;
    zeige(
      h("h2", {}, "Zwei Modelle suchen den Grund, du entscheidest"),
      h("p", { class: "einleitung" }, "Der Bund ändert den Preis oder die Regel einer Laboranalyse. Steht im Kommentar des Bundesamts für Gesundheit (BAG), warum? Ein Leser markiert die Sätze, die den Grund nennen. Ein Gegenleser versucht, jeden davon zu widerlegen."),
      leiste(now, act, now.run && now.at >= act.end() ? "Nochmals" : "Starten", false),
      h("div", { class: "zwei" },
        h("div", {}, aenderung(fall),
          h("p", { class: "jetzt", role: "status" }, begun ? geschehen(state?.path ? state : null, now.live?.waiting) : "Drück auf «Starten». Dann siehst du jeden Schritt, sobald er gemacht ist."),
          fehler && h("p", { class: "fehler", role: "alert" }, fehler,
            now.live?.failed && h("button", { onclick: () => act.send(`/api/runs/${now.live.run}/continue`, {}) }, "Weiter")),
          abschnitt(fall, begun ? state : null)),
        // when the run waits for the person, the decision stands on top, where it is seen without scrolling
        h("aside", {}, wahl(fall, begun ? state : null, decide), weg(begun ? state : null, running, now.live?.waiting), kosten(begun ? state : null))));
  }, { pause: false });
}

/* ---------- 2. Interrupt and go on ---------- */

/** Everything that happened in a run, by the clock: programs started and killed, steps saved. */
function zeilen(run, state = run.steps.at(-1), events = run.events) {
  let asked = 0;
  const calls = state?.calls ?? [];
  const steps = (state?.path ?? []).map((p) => {
    const call = p.step === "reader" || p.step === "critic" ? calls[asked++] : null;
    const was = p.step === "reader" ? "Der Leser hat geantwortet." : p.step === "code" ? "Die Code-Prüfung ist fertig. Der Stand ist gespeichert."
      : p.step === "critic" ? `Der Gegenleser hat Satz ${nr(p.sid)} geprüft.` : "Du hast entschieden.";
    return { at: p.at, text: was + (call ? ` Frage ${asked} an ein Modell.` : "") };
  });
  const programs = events.map((e, i) => ({
    at: e.at, cut: true,
    text: e.what === "killed" ? `Programm ${e.pid} wird mitten im Lauf beendet.`
      : i ? `Programm ${e.pid} startet und liest den gespeicherten Stand.` : `Programm ${e.pid} startet.`,
  }));
  return [...steps, ...programs].sort((a, b) => a.at - b.at);
}

function weitermachen() {
  spieler((now, act) => {
    const fall = cases[now.change];
    const live = now.live;
    const alle = now.run ? zeilen(now.run) : live ? zeilen(null, live.state, live.events) : [];
    const list = now.run ? alle.slice(0, now.at + 1) : alle;
    const state = now.run ? now.run.steps.at(-1) : live?.state;
    const stands = live?.alive && live.state?.path?.at(-1)?.step === "code" && !live.events.some((e) => e.what === "killed");
    const killed = live && !live.alive && live.events.at(-1)?.what === "killed";
    const done = now.run ? now.at >= act.end() : live?.state?.halt;
    const reader = (state?.calls ?? []).filter((c) => c.role === "reader");
    const twice = new Set(reader.map((c) => `${c.round} ${c.attempt}`)).size !== reader.length;
    zeige(
      h("h2", {}, "Ein Lauf überlebt den Abbruch"),
      h("p", { class: "einleitung" }, "Nach jedem Schritt wird der Stand gespeichert. Hier steht der Lauf nach der Code-Prüfung still, das Programm wird beendet und neu gestartet. Es macht dort weiter, wo es war, und fragt kein Modell ein zweites Mal."),
      leiste(now, act, "Starten", true),
      now.error && h("p", { class: "fehler", role: "alert" }, now.error),
      h("div", { class: "zwei" },
        h("div", {},
          h("h3", {}, "Was der Reihe nach geschah"),
          list.length ? h("ol", { class: "verlauf", role: "status" }, list.map((z) => h("li", { class: z.cut ? "schnitt" : null }, h("span", { class: "wert" }, uhr(z.at)), z.text)))
            : h("p", {}, "Noch nichts. Drück auf «Starten»."),
          live?.waiting && h("p", { class: "jetzt" }, "Der Leser wartet auf das lokale Modell."),
          stands && h("p", { class: "jetzt" }, live.state.marked ? `Der Lauf steht still. Gespeichert ist: Der Leser hält ${saetze(live.state.marked)} für den Grund.` : "Der Lauf steht still. Gespeichert ist: Die Antwort des Lesers war nicht lesbar, er wird noch einmal gefragt."),
          done && h("p", { class: "jetzt" }, twice ? "Eine Frage wurde doppelt gestellt." : `Der Leser wurde ${reader.length === 1 ? "einmal" : `${reader.length}-mal`} gefragt, keine Frage zweimal. Der Lauf wartet jetzt auf deine Entscheidung, wie ohne Abbruch.`),
          !now.run && live && h("div", { class: "knoepfe" },
            h("button", { disabled: !stands || now.sending, onclick: () => act.send(`/api/runs/${live.run}/stop`, {}) }, "Programm beenden"),
            h("button", { disabled: !killed || now.sending, onclick: () => act.send(`/api/runs/${live.run}/continue`, {}) }, "Neu starten"))),
        h("aside", {}, aenderung(fall), h("div", { class: "block" }, weg(list.length ? (now.run ? stand(now.run, list) : live?.state) : null, live?.alive && !stands, live?.waiting)))));
  }, { pause: true });
}
/** The saved state that belongs to the lines shown so far. */
const stand = (run, list) => run.steps.findLast((s) => (s.path?.at(-1)?.at ?? 0) <= list.at(-1).at) ?? null;

/* ---------- 3. The instruction ---------- */

const teile = (text) => text.split(/(?<=[.!?:])\s+|\n+/).filter(Boolean);
/** Sentences of both texts, by the longest common subsequence: kept, removed or new. */
function vergleich(alt, neu) {
  const n = alt.length, m = neu.length, l = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) l[i][j] = alt[i] === neu[j] ? l[i + 1][j + 1] + 1 : Math.max(l[i + 1][j], l[i][j + 1]);
  const same = { alt: new Set(), neu: new Set() };
  for (let i = 0, j = 0; i < n && j < m;) {
    if (alt[i] === neu[j]) { same.alt.add(i++); same.neu.add(j++); } else if (l[i + 1][j] >= l[i][j + 1]) i++; else j++;
  }
  return same;
}
const markiert = (text, tag, same) => {
  let i = 0;
  return text.split("\n").map((line, k) => [k ? "\n" : null, teile(line).map((t) => [same.has(i++) ? t : h(tag, {}, t), " "])]);
};

function anweisung() {
  const suche = results?.search;
  const kopf = [
    h("h2", {}, "Ein Programm verbessert die Anweisung"),
    h("p", { class: "einleitung" }, "Der Leser arbeitet nach einer Anweisung, die mit Claude entworfen wurde. Hier heisst sie «von Hand», weil kein Programm sie optimiert hat. Das Programm GEPA lässt ihn üben, zeigt einem grossen Modell seine Fehler und lässt es eine neue Anweisung schreiben. Die beste behält es."),
  ];
  if (!suche) return zeige(kopf,
    h("p", { class: "jetzt" }, "Das Programm ist noch nicht gelaufen. Hier steht die Anweisung, mit der es beginnt."),
    h("div", { class: "block" }, h("h3", {}, "Anweisung von Hand"), h("div", { class: "anweisung" }, instructions.hand)));
  if (!instructions.gepa) return zeige(kopf,
    h("p", { class: "jetzt" }, suche.candidates
      ? `Das Programm schrieb ${suche.candidates - 1} neue Anweisungen. Keine war bei der Auswahl besser als die von Hand (${suche.hand_score.toFixed(2)} von 1.00 Punkten). Sie bleibt.`
      : "Das Programm fand keine bessere Anweisung. Die von Hand bleibt."),
    h("div", { class: "block" }, h("h3", {}, "Anweisung von Hand, unverändert"), h("div", { class: "anweisung" }, instructions.hand)),
    h("p", { class: "klein" }, "Die Punkte dienten nur der Auswahl. Sie sind kein Ergebnis der Messung."));
  const same = vergleich(teile(instructions.hand), teile(instructions.gepa));
  zeige(kopf,
    h("div", { class: "nebeneinander" },
      h("div", {}, h("h3", {}, "Vorher, von Hand"), h("p", { class: "klein" }, `Punkte bei der Auswahl: ${suche.hand_score.toFixed(2)} von 1.00. Durchgestrichen ist, was wegfiel.`),
        h("div", { class: "anweisung" }, markiert(instructions.hand, "del", same.alt))),
      h("div", {}, h("h3", {}, "Nachher, vom Programm"),
        h("p", { class: "klein" }, `Punkte bei der Auswahl: ${suche.best_score.toFixed(2)} von 1.00. Unterstrichen ist, was neu ist.`),
        h("div", { class: "anweisung" }, markiert(instructions.gepa, "ins", same.neu)))),
    h("p", { class: "jetzt" }, "Diese Zahl diente zur Auswahl. Ob die Anweisung besser ist, zeigt nur «Die Messung»."));
}

/* ---------- 4. The measurement ---------- */

const FRAGEN = [
  { id: "A1", frage: "Hilft ein grösseres Modell?", was: "Der Leser ist einmal ein grosses und einmal das kleine Modell, mit derselben Anweisung.", a: "grosser Leser", b: "kleiner Leser" },
  { id: "A2", frage: "Hilft der Gegenleser?", was: "Der Gegenleser prüft die Antworten des kleinen Lesers nach.", a: "kleiner Leser mit Gegenleser", b: "kleiner Leser allein" },
  { id: "A3", frage: "Schreibt das Programm die bessere Anweisung?", was: "Das Programm schreibt neue Anweisungen für den kleinen Leser. Ist eine bei der Auswahl besser als die von Hand, wird sie hier gegen diese gemessen.", a: "Anweisung vom Programm", b: "Anweisung von Hand" },
];
function messung() {
  zeige(
    h("h2", {}, "War der zweite Agent sein Geld wert?"),
    h("p", { class: "einleitung" }, results ? `Gemessen an ${results.judged} Änderungen, die beim Schreiben, Verbessern und Auswählen der Anweisungen niemand benutzt hat.` : "Drei Fragen, gemessen an Änderungen, die beim Schreiben, Verbessern und Auswählen der Anweisungen niemand benutzt hat. Noch ist nichts gemessen. Hier steht die Regel, die vorher feststand."),
    h("div", { class: "block" }, FRAGEN.map((f) => {
      const r = results?.comparisons?.[f.id];
      return h("section", { class: "frage", "data-frage": f.id },
        h("div", {}, h("h3", {}, f.frage), h("p", {}, f.was)),
        r?.n ? h("div", {},
          h("div", { class: "paar" },
            h("p", {}, h("span", { class: "wert" }, `${r.a} von ${r.n}`), `fehlerfrei gelesen: ${f.a}`),
            h("p", {}, h("span", { class: "wert" }, `${r.b} von ${r.n}`), `fehlerfrei gelesen: ${f.b}`)),
          h("p", { class: "klein" }, `Nur links fehlerfrei: ${r.only_a}. Nur rechts fehlerfrei: ${r.only_b}.`),
          h("p", {}, h("strong", {}, r.satz)))
          : h("p", {}, r ? h("strong", {}, r.satz) : "Noch nicht gemessen."));
    })),
    results?.note && h("p", { class: "jetzt" }, results.note),
    results && h("p", { class: "klein", "data-recount": "" }, "Nachträglich gerechnet: Einige Änderungen stammen aus demselben Abschnitt. Zählt man sie als eine, hält der Vorteil des grossen Lesers (11 Abschnitte zu 0). Der Vorteil des Gegenlesers ist dann nicht gezeigt (4 zu 0)."),
    h("div", { class: "regel" }, h("h3", {}, "So wird gezählt"),
      h("p", {}, "«Fehlerfrei gelesen» heisst: Der Leser zeigt genau die Sätze als Grund, die ein Mensch vorher angekreuzt hat, keinen mehr und keinen weniger. Nennt der Text keinen Grund, darf er auch keinen zeigen."),
      h("p", {}, "Jede Änderung wird dreimal gelesen. Sie zählt als fehlerfrei, wenn mindestens zwei der drei Durchgänge es sind."),
      h("p", {}, "Ein Vorteil gilt als gezeigt, wenn er zu gross ist für einen Zufall: zum Beispiel 6 Änderungen besser und keine schlechter, oder 8 zu 1. Bei 5 zu 0 ist er noch nicht gezeigt.")));
}

/* ---------- the frame ---------- */

function zeige(...children) {
  const focus = document.activeElement?.closest?.("button, select, a") && document.activeElement;
  const mark = focus && main.contains(focus) ? focus.textContent : null;
  main.replaceChildren(...children.flat(9).filter(Boolean));
  if (mark) [...main.querySelectorAll("button, select, a")].find((n) => n.textContent === mark)?.focus({ preventScroll: true });
}

const ANSICHTEN = { ablauf, weitermachen, anweisung, messung };
function oeffne() {
  clearTimeout(timer);
  const name = location.hash.slice(1) in ANSICHTEN ? location.hash.slice(1) : "ablauf";
  for (const a of document.querySelectorAll("nav a")) a.hash === `#${name}` ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current");
  ANSICHTEN[name]();
}
addEventListener("hashchange", () => { oeffne(); scrollTo(0, 0); });
(async () => {
  if (location.protocol.startsWith("http")) try { Object.assign(server, await api("/api/status")); } catch { /* a plain file server: stored runs only */ }
  oeffne();
})();
