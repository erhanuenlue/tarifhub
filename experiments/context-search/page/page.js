"use strict";
// The page of the experiment «Suche mit Kontextzeile». It shows what stored.js holds; behind serve.py it also searches live.
// It computes no result: ranks come from the search, the numbers of the measurement from results.json.

const D = window.STORED;
const CAP = 30; // more than 30 passages read counts as 30
const MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"];
const VIEWS = [
  { id: "suche", name: "Zweimal gesucht", term: "Retrieval", show: showSearch },
  { id: "zeile", name: "Die Zeile", term: "Contextual Retrieval", show: showLine },
  { id: "messung", name: "Die Messung", term: "Evaluation", show: showMeasurement },
];
const EXAMPLE = "2024-07-01/p6/s3.2/2"; // «Für den Tarif der Position 1368.00 …» names neither the test nor the year
const LABEL = "Zeile von Claude, nur für die Suche";
const TODAY_MEANS =
  "«Suche heute» ist die Rangfolge des Produkts, hier über alle neun Kommentare zugleich. Das Produkt selbst sucht innerhalb eines Kommentars; dort war bei 73 von 76 Fragen in den ersten fünf Stellen alles da.";

const state = { live: false, ready: false, asked: null, choosing: false, step: 0 };
const byId = new Map(D.passages.map((p, n) => [p.id, n]));

// --- small helpers -----------------------------------------------------------------------------------------

/** An element; text is always set as text, never read as HTML. */
function el(tag, attributes, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes || {})) {
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else if (value === true) node.setAttribute(name, "");
    else if (value !== false && value != null) node.setAttribute(name, value);
  }
  node.append(...children.flat().filter((c) => c != null && c !== false));
  return node;
}
const say = (text) => (document.getElementById("said").textContent = text);
const date = (iso) => `${+iso.slice(8)}. ${MONTHS[+iso.slice(5, 7) - 1]} ${iso.slice(0, 4)}`;
const month = (iso) => `${MONTHS[+iso.slice(5, 7) - 1]} ${iso.slice(0, 4)}`;
const passages = (n) => (n === 1 ? "1 Stelle" : `${n} Stellen`);
const words = (text) => text.normalize("NFC").match(/\d+(?:[.,]\d+)*|\p{L}+/gu) || [];
const FILLERS = new Set(
  ("aber alle als also am an auch auf aus bei beim bin bis da damit dann darf das dass dem den denn der des die dies diese dieser dieses doch dort du durch ein eine einem einen einer " +
    "eines er es etwas für gegen gibt hat hatte habe haben hier ich ihr im in ins ist ja jetzt kann kein keine können man mehr mein meine meinem meinen meiner mich mir mit muss nach nicht noch " +
    "nur ob oder ohne schon sein seine sich sie sind so über um und uns unter vom von vor war warum was weil welche welchem welchen welcher welches wenn wer werden wie wieder wird wo wurde wurden zu zum zur zwischen").split(" "),
);
/** The words of a question that stand in the line and not in the passage: the ones the line adds to the word search. */
function added(question, passage) {
  const has = (text) => new Set(words(text).map((w) => w.toLowerCase()));
  const [line, original] = [has(passage.line), has(passage.text)];
  const seen = new Set();
  return words(question).filter((w) => {
    const low = w.toLowerCase();
    if (seen.has(low) || FILLERS.has(low) || !line.has(low) || original.has(low)) return false;
    return seen.add(low);
  });
}
/** The first words for the short preview, without the list marks a passage may begin with («- - o nicht traumatische …»). */
const preview = (text) => text.replace(/^(?:[-•]\s+|o\s+)+/, "");
const quoted = (list) => list.map((w) => `«${w}»`).join(", ");

function tile(kind, term, name, note, button) {
  const inside = [el("span", { class: "term" }, term), el("span", { class: "name" }, name), note ? el("span", { class: "note" }, note) : null];
  return button ? el("button", { type: "button", class: "tile " + kind, ...button }, inside) : el("div", { class: "tile " + kind }, inside);
}
function arrow() {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 14");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", "M0 5.75h14v2.5H0zM13 0l11 7-11 7z");
  svg.append(path);
  return el("span", { class: "to", "aria-hidden": "true" }, svg);
}
const place = (p) => `${month(p.edition)}, Abschnitt ${p.section}`;
const claudeLine = (p) => el("div", { class: "said", "data-testid": "line" }, el("span", { class: "small" }, LABEL), el("p", {}, p.line));
const original = (p, note) =>
  el("div", { class: "original", "data-testid": "original" }, el("span", { class: "small" }, note || "Original des BAG, ganzer Wortlaut der Stelle"), el("p", { "data-testid": "original-text" }, p.text));
const pdf = (p) =>
  el("a", { href: `${D.documents[p.edition]}#page=${p.page}`, target: "_blank", rel: "noreferrer" }, `Seite ${p.page} im PDF des BAG öffnen`);

// --- 1. the same question, searched twice --------------------------------------------------------------------

const GROUPS = [
  ["earlier", "Mit der Zeile früher gefunden", (q) => q.read.line < q.read.today],
  ["same", "Gleich", (q) => q.read.line === q.read.today],
  ["later", "Mit der Zeile später gefunden", (q) => q.read.line > q.read.today],
];
/** The page opens with the question whose gain is the median of the first group, so that nobody takes the best for the rule. */
function opening() {
  const first = D.questions.filter(GROUPS[0][2]).sort((a, b) => a.read.today - a.read.line - (b.read.today - b.read.line));
  return first.length ? first[Math.floor((first.length - 1) / 2)] : D.questions[0];
}

function hit(p, rank, needed, question) {
  return el(
    "li",
    {},
    el(
      "button",
      { type: "button", class: "hit" + (needed ? " needed" : ""), onclick: () => openPassage(p, question, needed), "data-passage": p.id },
      el("span", { class: "value" }, String(rank)),
      el("span", { class: "place" }, place(p)),
      el("span", { class: "start" }, preview(p.text)),
      needed ? el("span", { class: "need" }, "gebraucht") : null,
    ),
  );
}

function column(side, question) {
  const ranking = question[side];
  const needed = new Set(question.needed ? question.needed[side] : []);
  const read = question.read ? question.read[side] : null;
  const last = Math.max(0, ...[...needed].map((n) => ranking.indexOf(n) + 1));
  const title =
    read === null ? "Die ersten zehn Stellen" : last > CAP ? `Nach ${CAP} Stellen fehlt noch etwas` : `Nach ${passages(read)} ist alles da`;
  const later = ranking.map((n, i) => [n, i + 1]).filter(([n, rank]) => rank > 10 && needed.has(n));
  const rail =
    side === "today"
      ? [tile("code", "Hybrid Retrieval", "Suche heute", "liest die Stelle")]
      : [tile("model", "Contextual Retrieval", "Kontextzeile", "von Claude"), arrow(), tile("code", "Hybrid Retrieval", "Suche mit Kontextzeile", "liest beides")];
  if (side === "line") [rail[0].style.flex, rail[2].style.flex] = ["0 0 212px", "1"];
  return el(
    "section",
    { "aria-label": side === "today" ? "Suche heute" : "Suche mit Kontextzeile", "data-testid": side },
    el("div", { class: "rail" }, rail),
    el("h2", { "data-testid": side + "-sentence", "data-read": read }, title),
    el("ol", { class: "hits" }, ranking.slice(0, 10).map((n, i) => hit(D.passages[n], i + 1, needed.has(n), question.text))),
    later.length
      ? el("div", { class: "later" }, el("p", { class: "small" }, "Erst weiter hinten:"), el("ol", { class: "hits" }, later.map(([n, rank]) => hit(D.passages[n], rank, true, question.text))))
      : null,
  );
}

/** One checkable reason: where the needed passage stands on both sides and which words of the question only its line has. */
function why(question) {
  if (!question.read) return el("p", { class: "why" }, "Für eine eigene Frage hat niemand festgelegt, welche Stellen es braucht. Darum zeigt die Seite nur beide Listen und behauptet nichts.");
  const both = question.needed.line.map((n) => ({ p: D.passages[n], today: question.today.indexOf(n) + 1, line: question.line.indexOf(n) + 1 }));
  const { p, today, line } = both.sort((a, b) => Math.abs(b.today - b.line) - Math.abs(a.today - a.line))[0];
  const only = added(question.text, p);
  const moved =
    today === line ? `Die gebrauchte Stelle «${place(p)}» steht auf beiden Seiten auf Platz ${line}.` : `Die gebrauchte Stelle «${place(p)}» steht links auf Platz ${today}, rechts auf Platz ${line}.`;
  const reason =
    line > today
      ? "Andere Stellen sind durch ihre Zeile nach vorn gerückt."
      : only.length
        ? `Nur in ihrer Zeile, nicht im Original, ${only.length === 1 ? "steht das Wort" : "stehen die Wörter"} ${quoted(only)} aus der Frage.`
        : "Kein Wort der Frage steht nur in ihrer Zeile. Die Suche vergleicht auch den Sinn, nicht nur Wörter.";
  return el("p", { class: "why", "data-testid": "why" }, el("b", {}, "Warum? "), moved, " ", reason);
}

/** Whose counts these are and from when: true also while a live search stands beside them. */
const counted = () => `${D.questions.length} Fragen der Messung, gespeichert am ${date(D.date)}`;

function chooser(current) {
  return el(
    "div",
    { class: "choose", id: "choose", "data-testid": "choose" },
    el("p", { class: "small" }, `${counted()}. Die zwei Zahlen: gelesene Stellen heute → mit Kontextzeile.`),
    GROUPS.map(([id, name, belongs]) => {
      const some = D.questions.filter(belongs);
      return el(
        "section",
        { "data-group": id },
        el("h3", {}, `${name}: ${some.length}`),
        el("ul", { tabindex: some.length > 6 ? "0" : null, "aria-label": name }, some.map((q) =>
          el("li", {}, el("button", { type: "button", "aria-current": q === current ? "true" : null, onclick: () => go("suche", q.id) }, el("span", {}, q.text), el("span", { class: "value", title: "gelesene Stellen heute und mit Kontextzeile" }, `${q.read.today} → ${q.read.line}`))),
        )),
      );
    }),
  );
}

function showSearch(id) {
  const chosen = D.questions.find((q) => q.id === id) || opening();
  const question = state.asked || chosen;
  const typed = question === state.asked;
  const input = el("input", { type: "text", name: "frage", maxlength: "400", "aria-label": "Eigene Frage", placeholder: "Eigene Frage eintippen", disabled: !state.live, value: typed ? question.text : null, autocomplete: "off" });
  const form = el("form", { onsubmit: (event) => { event.preventDefault(); void ask(input.value); } }, input, el("button", { class: "button", disabled: !state.live || !state.ready }, "Suchen"));
  const hint = !state.live ? "Eigene Fragen gehen, wenn die Seite über serve.py läuft." : !state.ready ? "Die Suche lädt noch, rund 20 Sekunden." : null;
  const origin = typed ? "Eigene Frage, eben auf diesem Computer gesucht" : question.self_written ? "Frage der Messung, vom Autor geschrieben" : "Frage der Messung, von einem Modell vorgeschlagen";
  const sides = question.needed && String([...question.needed.today].sort()) !== String([...question.needed.line].sort());
  foot(
    question.read ? `«Gebraucht» heisst: Diese Stelle gehört zur Antwort. Festgelegt hat das der Autor, bevor gesucht wurde. ` : "",
    "Ein Klick auf eine Stelle zeigt ihre Zeile und das Original. ",
    TODAY_MEANS,
  );
  return [
    el(
      "section",
      { class: "head ask" },
      el(
        "div",
        {},
        el("p", {}, `Dieselbe Frage, zweimal gesucht in ${D.passages.length} Textstellen des Bundesamts für Gesundheit (BAG)`),
        el("h1", { "data-testid": "question" }, question.text),
        el("p", { class: "about" }, el("span", { class: "state " + (typed ? "live" : "stored"), "data-testid": "state" }, typed ? "live" : "gespeichert"), typed ? origin : `${origin}, ${date(D.date)}`),
      ),
      el(
        "div",
        {},
        form,
        el("p", { class: "way" }, el("button", { type: "button", class: "link", "aria-expanded": String(state.choosing), "aria-controls": "choose", onclick: () => { state.choosing = !state.choosing; draw(); document.querySelector("[aria-controls=choose]").focus(); } }, state.choosing ? "Auswahl schliessen" : `Aus ${D.questions.length} Fragen wählen`)),
        state.choosing ? null : el("p", { class: "small", "data-testid": "groups" }, `${counted()}. Mit der Zeile ${GROUPS.map(([, , belongs], i) => ["früher gefunden:\u00a0", "gleich:\u00a0", "später:\u00a0"][i] + D.questions.filter(belongs).length).join(", ")}`),
        hint ? el("p", { class: "small", "data-testid": "hint" }, hint) : null,
      ),
    ),
    state.choosing ? chooser(typed ? null : question) : null,
    el("div", { class: "two" }, column("today", question), column("line", question)),
    why(question),
    sides ? el("p", { class: "small", style: "margin-top:8px" }, "Für diese Frage genügt eine von zwei Auswahlen. Jede Seite zeigt die, die sie früher beisammen hat.") : null,
  ];
}

async function ask(text) {
  text = text.trim();
  if (!text) return;
  say("Die Suche läuft.");
  try {
    const response = await fetch("api/search", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question: text }) });
    const found = await response.json();
    if (!response.ok) return say(found.error);
    state.asked = { text, today: found.today.map((pid) => byId.get(pid)), line: found.line.map((pid) => byId.get(pid)) };
    state.choosing = false;
    draw();
    document.querySelector("[name=frage]").focus();
    say("Beide Listen sind da.");
  } catch {
    say("Der Server antwortet nicht.");
  }
}

function openPassage(p, question, needed) {
  const box = document.getElementById("passage");
  const only = question ? added(question, p) : [];
  box.replaceChildren(
    el("div", { class: "row" }, el("h2", { id: "passage-title" }, place(p)), el("button", { type: "button", class: "link", onclick: () => box.close() }, "Schliessen")),
    el("p", {}, `Kommentar gültig ab ${date(p.edition)}, Seite ${p.page}`, needed ? ", für die Antwort gebraucht" : ""),
    claudeLine(p),
    original(p),
    question ? el("p", { style: "margin-top:14px" }, only.length ? `Wörter der Frage, die nur in der Zeile stehen: ${quoted(only)}.` : "Kein Wort der Frage steht nur in der Zeile.") : null,
    el("p", { class: "ways" }, pdf(p), el("a", { href: "#zeile/" + p.id, onclick: () => { box.close(); state.step = 0; } }, "Woher diese Zeile kommt")),
  );
  box.showModal();
  box.scrollTop = 0;
}

// --- 2. where the line comes from ----------------------------------------------------------------------------

const STEPS = [
  { kind: "code", term: "Chunk", name: "Stelle", title: "Wovon handelt das?" },
  { kind: "code", term: "Dokument im Prompt", name: "Ganzer Kommentar", title: "Claude liest den ganzen Kommentar und dazu die Stelle" },
  { kind: "model", term: "Generation", name: "Zeile", title: "Claude schreibt eine Zeile, die sagt, wohin die Stelle gehört" },
  { kind: "code", term: "Validierung", name: "Prüfung", title: "Code prüft, was sich ohne Verstehen prüfen lässt" },
  { kind: "code", term: "Index", name: "Suchtext", title: "Was die Suche liest" },
];
const NOTES = [null, null, "Claude", null, null];

const DETAILS = [
  (p) => [
    original(p, "Eine Stelle, so wie die Suche heute sie liest"),
    el("aside", {}, el("p", {}, "Eine Stelle ist ein kurzes Stück aus einem Kommentar des BAG. Für sich allein sagt sie oft nicht, wovon sie handelt."), el("p", {}, "Wer in eigenen Worten fragt, findet sie darum nicht immer: Die Suche heute kennt nur, was in der Stelle steht.")),
  ],
  (p) => {
    const own = D.passages.filter((other) => other.edition === p.edition);
    return [
      el("div", { class: "whole", tabindex: "0", role: "region", "aria-label": "Der ganze Kommentar" }, own.map((other) => (other === p ? el("div", { class: "here" }, el("b", {}, "Diese Stelle"), el("p", {}, other.text)) : el("p", {}, other.text)))),
      el("aside", {}, el("p", {}, `Kommentar des BAG, gültig ab ${date(p.edition)}: ${own.length} Stellen. Im Ganzen gelesen ist klar, worum es bei jeder geht.`), el("details", {}, el("summary", { class: "link" }, "Die Anweisung an Claude"), el("pre", {}, D.instruction)), el("p", {}, pdf(p))),
    ];
  },
  (p) => [claudeLine(p), el("aside", {}, el("p", {}, `Geschrieben von Claude (${p.written.model}) in ${String(p.written.seconds).replace(".", ",")} Sekunden, einmal für alle Fragen. Die Fragen kannte Claude nicht.`), el("p", {}, "Die Zeile ist kein Text des BAG und kein Beleg. Sie lenkt nur die Suche."))],
  (p) => [
    el("ul", { class: "checks", "data-testid": "checks" }, [
      ["Ein einziger Absatz, nicht leer, nicht abgeschnitten", "ja"],
      [D.most_words ? `Höchstens ${D.most_words} Wörter` : "Wörter", String(p.line.split(/\s+/).length)],
      ["Zeile und Stelle zusammen höchstens 512 Tokens, mehr liest die Suche nicht", String(p.tokens)],
      ["Nummern und Jahre, die nirgends im Kommentar stehen", p.foreign.length ? p.foreign.join(", ") : "keine"],
    ].map(([what, found]) => el("li", {}, el("span", {}, what), el("span", { class: "value" }, found)))),
    el("aside", {}, el("p", {}, "Ob die Zeile inhaltlich stimmt, prüft Code nicht."), el("p", {}, "Darum zeigt die Seite als Fund immer das Original des BAG, nie die Zeile.")),
  ],
  (p) => [
    el(
      "div",
      { class: "reads" },
      [
        ["Heute", "nur die Stelle", null],
        ["Mit Überschrift", "Code setzt sie davor, ohne Modell", el("p", { class: "front code" }, p.heading)],
        ["Mit Kontextzeile", "Claude hat sie geschrieben", el("div", { class: "front model" }, el("span", { class: "small" }, LABEL), el("p", {}, p.line))],
      ].map(([name, about, front]) => el("section", {}, el("h3", {}, name), el("p", {}, about), front, el("p", {}, front ? `${p.text.slice(0, 110).replace(/\s\S*$/, "")} … (dieselbe Stelle, ganz)` : p.text))),
    ),
  ],
];

function showLine(id) {
  const p = D.passages[byId.get(id) ?? byId.get(EXAMPLE)];
  const step = STEPS[state.step];
  foot(state.step === 4 ? "Die einfache Überschrift ist die Gegenfrage des Versuchs: Braucht es dafür überhaupt ein Modell?" : "Beispiel aus den 106 Stellen des Versuchs. Jede Stelle der ersten Ansicht führt zu ihrer eigenen Zeile.");
  return [
    el("section", { class: "head" }, el("h1", {}, "Woher die Zeile kommt"), el("p", { class: "about" }, `Das geschieht einmal im Voraus, nicht bei jeder Frage. Beispiel: ${place(p)}`)),
    el(
      "nav",
      { class: "rail steps", "aria-label": "Schritte", style: "margin-top:12px" },
      STEPS.flatMap((s, i) => [i ? arrow() : null, tile(s.kind, s.term, s.name, NOTES[i], { "aria-pressed": String(i === state.step), "data-step": i, onclick: () => { state.step = i; draw(); document.querySelector(`[data-step="${i}"]`).focus(); } })]),
    ),
    el("section", { class: "step" + (state.step === 4 ? " wide" : ""), "data-testid": "step" }, el("h2", { style: "grid-column:1/-1" }, step.title), DETAILS[state.step](p)),
  ];
}

// --- 3. the measurement --------------------------------------------------------------------------------------

const COUNTED = "Gezählt wird, wie viele Stellen man von oben lesen muss, bis alles da ist, was die Antwort braucht. Mehr als 30 zählt als 30.";
const RECOUNT = "Nachträglich gerechnet: Für mehrere Fragen kommt dieselbe Stelle als Beleg infrage. Zählt man so verbundene Fragen als eine, hält der Vorteil gegen heute (p\u00a0=\u00a00.0012). Der Vorteil gegen die Überschrift hält nicht (p\u00a0=\u00a00.0786).";
const SHOWN = "«Gezeigt» heisst: Ein so grosser Unterschied käme durch Zufall in weniger als 5 von 100 Fällen vor (p unter 0.05, exakter Wilcoxon-Test für Paare).";
const OTHERS = {
  "T-e5": "Suche heute, nur nach Sinn",
  "U-e5": "Mit Überschrift, nur nach Sinn",
  "K-e5": "Mit Kontextzeile, nur nach Sinn",
  "K-other": "Zeile nach der anderen Anweisung",
  "K-local": "Zeile von einem kleinen Modell auf diesem Mac",
  "K-swapped": "Gegenprobe: Jede Stelle trägt eine fremde Zeile",
  "T-dates": "Suche heute, ein Datum in der Frage grenzt die Ausgabe ein",
};

/** How many of the questions count, and that the rule came first. */
function counting({ tasks, counted: valid }) {
  const struck = tasks - valid;
  return `Die Regel stand fest, bevor die Fragen ins Programm kamen. Von ${tasks} Fragen zählen ${valid}` + (struck ? `, ${struck === 1 ? "eine wurde" : `${struck} wurden`} gestrichen.` : ".");
}

function rule(sheet) {
  const part = (title, ...text) => el("section", {}, el("h3", {}, title), text.map((t) => el("p", {}, t)));
  return el(
    "details",
    { class: "fixed", "data-testid": "rule" },
    el("summary", { class: "link" }, "Die Regel im Einzelnen"),
    el(
      "div",
      { class: "rule" },
      part("Die Fragen", `${sheet.proposed} Fragen hat ein Modell vorgeschlagen, ${sheet.self_written} hat der Autor selbst geschrieben. Zu jeder hat er angekreuzt, welche Sätze die Antwort braucht, ohne die Suche zu sehen.`),
      part("Die Zahl", COUNTED),
      part("Erster Vergleich: Zeile gegen heute", "Muss man mit der Kontextzeile weniger Stellen lesen als mit der Suche heute?"),
      part("Zweiter Vergleich: Zeile gegen Überschrift", "Und weniger als mit einer Überschrift, die Code gratis davorsetzt? Sonst bräuchte es das Modell vielleicht nicht. Er zählte nur, falls der erste etwas zeigt."),
      part("Wann etwas gezeigt ist", SHOWN),
      part("Wann nicht", "Mit weniger als 30 Fragen wäre nichts getestet worden, nur beschrieben. «Nicht gezeigt» hiesse nicht, dass beide gleich gut sind."),
    ),
  );
}

function headline(decision) {
  if (!decision.tested) return "Zu wenige Fragen für eine Aussage";
  const [b1, b2] = [decision.B1_K_against_T, decision.B2_K_against_U];
  if (!b1.shown) return "Dass die Zeile hilft, ist nicht gezeigt";
  if (b1.direction === "more") return "Mit der Zeile muss man mehr lesen";
  if (!b2.shown) return "Die Zeile hilft. Ob es dafür ein Modell braucht, ist nicht gezeigt";
  return b2.direction === "fewer" ? "Die Zeile hilft. Ob sie mehr hilft als eine einfache Überschrift, ist nicht gesichert" : "Die Zeile hilft, die einfache Überschrift hilft mehr";
}

function verdict(test, other) {
  const p = test.p < 0.0001 ? "p\u00a0unter\u00a00.0001" : `p\u00a0=\u00a0${test.p.toFixed(4)}`;
  if (test.role === "hint only") return `Nur ein Hinweis, weil der erste Vergleich nichts zeigt (${p}).`;
  if (!test.shown) return `Ein Vorteil ist nicht gezeigt (${p}).`;
  return test.direction === "fewer" ? `Nach der Regel ist ein Vorteil der Kontextzeile gezeigt (${p}).` : `Gezeigt ist ein Nachteil der Kontextzeile gegenüber ${other} (${p}).`;
}

function compared(title, counts, sentence, id) {
  const all = counts.fewer + counts.same + counts.more;
  const kinds = [["fewer", "weniger"], ["same", "gleich"], ["more", "mehr"]];
  return el(
    "section",
    { class: "compared", "data-testid": id },
    el("h3", {}, title),
    el("div", { class: "bar", role: "img", "aria-label": kinds.map(([k, name]) => `${counts[k]} von ${all} Fragen ${name}`).join(", ") }, kinds.map(([k, name]) => (counts[k] ? el("div", { class: k, style: `flex:${counts[k]} 1 0` }, el("span", { class: "value", "data-count": k }, String(counts[k])), " " + name) : null))),
    el("p", { class: "small" }, `Mit der Kontextzeile in ${counts.fewer} von ${all} Fragen weniger Stellen gelesen, in ${counts.same} gleich viele, in ${counts.more} mehr.`),
    el("p", {}, el("b", {}, sentence)),
  );
}

function showMeasurement() {
  const R = D.results;
  foot(`Gemessen am ${date(D.date)}. ${TODAY_MEANS}`);
  const { decision } = R;
  const arms = [["Suche heute", R.all.arms.T], ["Mit Überschrift", R.all.arms.U], ["Mit Kontextzeile", R.all.arms.K], ...Object.entries(R.described_only).map(([arm, found]) => [OTHERS[arm], found])];
  return [
    el("section", { class: "head" }, el("h1", { "data-testid": "headline" }, headline(decision)), el("p", { class: "about" }, el("span", { class: "state stored" }, "gespeichert"), `${date(D.date)}. ${counting(R.sheet)}`), el("p", { class: "about" }, COUNTED)),
    compared("Zeile gegen heute", R.all.K_against_T, decision.tested ? verdict(decision.B1_K_against_T, "der Suche heute") : "Nur beschrieben, nicht getestet.", "b1"),
    compared("Zeile gegen Überschrift: Braucht es dafür ein Modell?", R.all.K_against_U, decision.tested ? verdict(decision.B2_K_against_U, "der Überschrift") : "Nur beschrieben, nicht getestet.", "b2"),
    el("p", { class: "small", style: "margin-top:14px" }, SHOWN),
    decision.tested && el("p", { class: "small", "data-testid": "recount" }, RECOUNT),
    el(
      "section",
      { class: "also" },
      el("h3", {}, "Nur beschrieben, ohne Test"),
      el("div", { class: "scroll", tabindex: "0", role: "region", "aria-label": "Tabelle" }, el(
        "table",
        {},
        el("thead", {}, el("tr", {}, ["Suche", "im Mittel gelesen", "alles in den ersten 5", "alles in den ersten 10"].map((t, i) => el("th", { class: i ? "number" : null, scope: "col" }, t)))),
        el("tbody", {}, arms.map(([name, found]) => el("tr", {}, el("td", {}, name), [found.mean.toFixed(1), `${found.first_5} von ${found.questions}`, `${found.first_10} von ${found.questions}`].map((v) => el("td", { class: "number" }, el("span", { class: "value" }, v)))))),
      )),
    ),
    rule(R.sheet),
  ];
}

// --- the frame -----------------------------------------------------------------------------------------------

const foot = (...text) => document.getElementById("foot").replaceChildren(el("p", { "data-testid": "foot" }, text.join("")));
const here = () => {
  const [view, ...rest] = decodeURIComponent(location.hash.slice(1)).split("/");
  return { view: VIEWS.find((v) => v.id === view) || VIEWS[0], rest: rest.join("/") };
};
function go(view, rest) {
  state.asked = null;
  state.choosing = false;
  const hash = "#" + view + (rest ? "/" + rest : "");
  if (location.hash === hash) draw();
  else location.hash = hash;
}

function draw() {
  const { view, rest } = here();
  const onTab = document.getElementById("tabs").contains(document.activeElement);
  document.getElementById("tabs").replaceChildren(
    ...VIEWS.map((v) =>
      el("button", { type: "button", role: "tab", id: "tab-" + v.id, "aria-selected": String(v === view), "aria-controls": "view", tabindex: v === view ? "0" : "-1", onclick: () => { location.hash = "#" + v.id; } }, el("b", {}, v.name), el("span", {}, v.term)),
    ),
  );
  document.getElementById("view").setAttribute("aria-labelledby", "tab-" + view.id);
  document.getElementById("view").replaceChildren(...view.show(rest).filter(Boolean));
  if (onTab) document.getElementById("tab-" + view.id).focus(); // the tabs are drawn anew: the focus stays on the chosen one
  const passage = document.querySelector(".whole .here");
  if (passage) passage.parentElement.scrollTop = passage.offsetTop - passage.parentElement.offsetTop - 60;
}

document.getElementById("tabs").addEventListener("keydown", (event) => {
  const at = VIEWS.indexOf(here().view);
  const next = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: VIEWS.length - 1 }[event.key];
  if (next === undefined) return;
  event.preventDefault();
  const to = VIEWS[(next + VIEWS.length) % VIEWS.length].id;
  location.hash = "#" + to; // draws the view and keeps the focus on the tabs
});
document.getElementById("passage").addEventListener("click", (event) => { if (event.target === event.currentTarget) event.currentTarget.close(); });
window.addEventListener("hashchange", () => { window.scrollTo(0, 0); draw(); });

/** On a large window the page is drawn larger, up to 1.3 times, as the console page does. */
function fit() {
  document.getElementById("page").style.zoom = Math.max(1, Math.min(1.3, window.innerWidth / 1280, window.innerHeight / 720));
}
window.addEventListener("resize", fit);

/** Behind serve.py the page searches live; opened as a file it only shows what is stored. */
async function connect() {
  if (!location.protocol.startsWith("http")) return;
  try {
    const found = await (await fetch("api/state")).json();
    const changed = !state.live || state.ready !== found.ready;
    [state.live, state.ready] = [true, found.ready];
    const typing = document.activeElement && document.activeElement.name === "frage" ? document.activeElement.value : null;
    if (changed) draw();
    if (typing !== null) { const field = document.querySelector("[name=frage]"); field.value = typing; field.focus(); }
    if (!found.ready) setTimeout(connect, 1500);
  } catch { /* no server: the stored results stay */ }
}
fit();
draw();
void connect();
