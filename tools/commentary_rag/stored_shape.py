"""The shape of the product page's responses on 20 December 2026, frozen: the reader of the stored runs.

The twelve live runs of docs/evidence/2026-12-20-agent-live/ were answered by the API of revision
5b580331. PR #229 then changed the evidence answer (a check on every block and on each role notice, a
computed difference on every text card, a fifth bridge kind) while its schema name stayed
``evidence-answer/1``. The live readers refuse the stored bodies, and the live model
(``evidence_answer.EvidenceAnswer``) would fill the new fields with ``None`` if a stored body passed
through it. This module reads exactly the shape of that day, and nothing else: the evidence answer,
the agent's search facts (``agent-search/1``) and the model's order (``evidence-order/1``), each with
the answer nested in it.

It is frozen with the stored files: ``stored-runs.json`` pins its SHA-256 beside theirs, and it
imports nothing of the live path, so the next change of the live shape cannot change it. Every key is
required, none has a default, no value is coerced, an unknown key is refused, and each fixed text
must be the one its code had that day (the rules of ``evidence_answer`` and of the console's
``lib/evidence.ts``, ``lib/agent-search.ts`` and ``lib/evidence-order.ts`` at fa901d67, which
``apps/tarifguard/lib/stored-shape.ts`` mirrors). It only checks: ``read`` returns nothing, and the
stored path serves the file's own keys and values, never a dump of these models.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SHA = r"^[0-9a-f]{64}$"
ISO_DATE = r"^\d{4}-\d{2}-\d{2}$"
BAG_CODE = r"^\d{4}\.\d{2}$"
ANSWER_ID = r"^ea-[0-9a-f]{16}$"
REFERENCE = r"^Fassung vom \d{1,2}\. [A-Za-zä]+ \d{4}$"
PASSAGE_ID = r"^\d{4}-\d{2}-\d{2}/p\d{1,4}/s[0-9A-Za-z.-]{1,32}/(fn)?\d{1,4}$"
MODEL_ID = r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,79}$"
APPROVAL_ID = r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$"

SEARCH_WAY = "Einfache Suche, 10 Passagen, keine Nachsuche"
NO_MODEL = "ohne Modell"
TEXT_LABEL = "Aus den beiden Listenfassungen übernommen"
NOTICES = {
    "comparison_stale": "Vergleich veraltet: diese Antwort wird nicht aus ihm gebaut",
    "comparison_unknown": "Vergleich unbekannt",
    "position_stale": "Daten dieser Position veraltet: ihr Inhalt wird zurückgehalten",
    "position_missing": "Position nicht im Vergleich",
    "value_unconfirmed": "Taxpunkte nicht von beiden Listenfassungen und der Änderung bestätigt",
    "text_unconfirmed": "Text der Arbeitsmappe nicht bestätigt",
    "column_not_offered": "Spalte im Original hier nicht anzeigbar: Änderung offen",
    "no_reason": "Kein freigegebener Grund vorhanden",
    "no_in_force": "Kein Inkrafttreten für diese Änderung freigegeben",
    "no_connection": "Kein freigegebener Zusammenhang vorhanden",
    "no_history": "Keine freigegebene Vorgeschichte vorhanden",
    "approval_void": "Eine Freigabe passt nicht mehr zu den Quellen und wird nicht gezeigt",
    "pair_withheld": "Zusammenhang zurückgehalten: eine Position ist veraltet",
    "pair_missing": "Zusammenhang zurückgehalten: eine Position fehlt im Vergleich",
    "search_unavailable": "Suche nicht ausgeführt",
}
SOURCE_LABELS = {
    "amendment_pdf": "Amtliche Änderung (PDF)",
    "full_list_pdf": "Analysenliste (PDF)",
    "full_list_xlsx": "Analysenliste (Arbeitsmappe)",
    "commentary_pdf": "Kommentar des BAG (PDF)",
}
ROLE_HEADINGS = {
    "grund": "Grund der Änderung",
    "inkrafttreten": "Inkrafttreten",
    "zusammenhang": "Zusammenhang der beiden Positionen",
    "vorgeschichte": "Vorgeschichte laut Kommentar, kein aktueller Entscheid",
}
AGENT_SCHEMA = "agent-search/1"
AGENT_WAY = "Agent: das Modell entscheidet über die Nachsuche"
OUTCOMES = {
    "finished": "Modell hat die Suche beendet",
    "searches_used": "Alle erlaubten Suchaufträge gebraucht",
    "not_configured": "Modell nicht eingerichtet oder nicht freigegeben",
    "search_model_unavailable": "Suchmodell nicht bereit: keine Nachsuche",
    "search_unavailable": "Einfache Suche nicht ausgeführt: keine Nachsuche",
    "budget": "Kostengrenze erreicht: kein weiterer Modellaufruf",
    "timeout": "Zeitlimit erreicht",
    "provider_error": "Modell nicht erreichbar",
    "model_mismatch": "Antwort eines anderen Modells: nicht verwendet",
    "incomplete": "Modellantwort unvollständig",
    "refused_by_model": "Modell hat die Anfrage abgelehnt",
    "protocol_error": "Modellantwort nicht verwertbar",
}
TECHNICAL = frozenset({"timeout", "provider_error", "model_mismatch", "not_configured", "search_model_unavailable"})
SEARCH_STATUS = {
    "ranked": "ausgeführt",
    "refused_arguments": "abgelehnt: Suchauftrag ungültig",
    "refused_repeat": "abgelehnt: Suche wiederholt",
    "refused_editions": "abgelehnt: Fassung nicht gewählt",
    "tool_error": "Fehler: Suche nicht ausgeführt",
}
ORDER_SCHEMA = "evidence-order/1"
ORDER_STATUS = {
    "ordered": "Reihenfolge vom Modell, nur innerhalb gleicher Position und Rolle",
    "nothing_to_order": "Nichts zu ordnen: feste Reihenfolge",
    "not_configured": "Modell nicht eingerichtet oder nicht freigegeben: feste Reihenfolge",
    "budget": "Kostengrenze erreicht: feste Reihenfolge",
    "timeout": "Zeitlimit erreicht: feste Reihenfolge",
    "late": "Ergebnis nach dem Zeitlimit: feste Reihenfolge",
    "provider_error": "Modell nicht erreichbar: feste Reihenfolge",
    "model_mismatch": "Antwort eines anderen Modells: feste Reihenfolge",
    "refused_by_model": "Modell hat abgelehnt: feste Reihenfolge",
    "incomplete": "Modellantwort unvollständig: feste Reihenfolge",
    "not_a_permutation": "Ergebnis keine vollständige Umordnung: feste Reihenfolge",
    "protocol_error": "Modellantwort nicht verwertbar: feste Reihenfolge",
}
ORDER_TECHNICAL = frozenset({"not_configured", "timeout", "late", "provider_error", "model_mismatch"})
ORIGINS = {"model": "Reihenfolge vom Modell geordnet", "fixed": "Feste Reihenfolge (Code)"}

Code = Annotated[str, Field(pattern=BAG_CODE)]
Edition = Annotated[str, Field(pattern=ISO_DATE)]
Sha = Annotated[str, Field(pattern=SHA)]
Count = Annotated[int, Field(ge=0)]
Positive = Annotated[int, Field(ge=1)]
Found = Literal["alle Teile", "einzelne Teile", "kein Teil", "nicht ermittelt"]


def micro(usd: float) -> int | None:
    """An amount in whole micro-dollars, or None (lib/agent-search.ts ``micro``)."""
    whole = round(usd * 1_000_000)
    return whole if whole / 1_000_000 == usd else None


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


# --------------------------------------------------------------------------- #
# The evidence answer of 20 December 2026
# --------------------------------------------------------------------------- #


class ChangeId(_Strict):
    position: Code
    field: str
    from_edition: Edition
    to_edition: Edition


class SourceRef(_Strict):
    kind: Literal["amendment_pdf", "full_list_pdf", "full_list_xlsx", "commentary_pdf"]
    label: str
    edition: Edition
    document_sha256: Sha
    mode: Literal["row", "text", "cells"]
    page: Positive | None
    find: list[str]
    occurrence: Count | None
    position: Code | None
    cells: list[Annotated[str, Field(pattern=r"^[A-Z]{1,3}[1-9][0-9]*$")]]
    bag_url: Annotated[str, Field(pattern=r"^https://")] | None

    @model_validator(mode="after")
    def _fixed(self) -> SourceRef:
        if self.label != SOURCE_LABELS[self.kind]:
            raise ValueError("a source's label is the fixed one of its kind")
        placed = self.position is not None and bool(self.cells) if self.mode == "cells" else self.page is not None
        if not placed:
            raise ValueError("a source names its page, or its workbook row and cells")
        return self


class FrozenRecord(_Strict):
    edition: Edition
    version: Positive
    record_hash: Sha


class ValueCard(_Strict):
    kind: Literal["value"]
    position: Code
    change: ChangeId | None
    unit: Literal["TP"]
    state: Literal["geändert", "unverändert"]
    from_value: str
    to_value: str
    from_edition: Edition
    to_edition: Edition
    difference: str | None
    difference_label: Literal["berechnet"] | None
    frozen: Annotated[list[FrozenRecord], Field(max_length=2)]
    sources: list[SourceRef]


class TextCard(_Strict):
    kind: Literal["text"]
    position: Code
    change: ChangeId
    column: str
    from_cell: str
    to_cell: str
    from_text: str
    to_text: str
    label: Literal["Aus den beiden Listenfassungen übernommen"]
    sources: list[SourceRef]


class SegmentRef(_Strict):
    document_sha256: Sha
    edition: Edition
    section: str
    page: Positive
    occurrence: Count
    passage_id: str
    start: Count
    end: Count
    sha256: Sha


class Bridge(_Strict):
    kind: Literal["a", "b", "c", "d"]
    position: Code
    label: str
    text: str | None
    sources: list[SourceRef]


class CommentaryCard(_Strict):
    kind: Literal["commentary"]
    role: Literal["grund", "inkrafttreten", "zusammenhang", "vorgeschichte"]
    role_heading: str
    positions: list[Code]
    changes: list[ChangeId]
    text: str
    segments: list[SegmentRef]
    bridges: list[Bridge]
    sources: list[SourceRef]
    approval: str
    found: Found

    @model_validator(mode="after")
    def _heading(self) -> CommentaryCard:
        if self.role_heading != ROLE_HEADINGS[self.role]:
            raise ValueError("a role's heading is fixed")
        return self


class Notice(_Strict):
    kind: Literal["notice"]
    code: Literal[
        "comparison_stale", "comparison_unknown", "position_stale", "position_missing",
        "value_unconfirmed", "text_unconfirmed", "column_not_offered", "no_reason", "no_in_force",
        "no_connection", "no_history", "approval_void", "pair_withheld", "pair_missing",
        "search_unavailable",
    ]
    text: str
    position: Code | None
    column: str | None
    reference: Annotated[str, Field(pattern=REFERENCE)] | None

    @model_validator(mode="after")
    def _fixed(self) -> Notice:
        if self.text != NOTICES[self.code]:
            raise ValueError("a notice's text is the fixed one of its code")
        return self


Element = Annotated[ValueCard | TextCard | CommentaryCard | Notice, Field(discriminator="kind")]


class Question(_Strict):
    positions: Annotated[list[Code], Field(min_length=1, max_length=2)]
    from_edition: Edition
    to_edition: Edition
    comparison_key: Sha


class Rank(_Strict):
    rank: Positive
    passage_id: str


class SearchRun(_Strict):
    positions: Annotated[list[Code], Field(min_length=1, max_length=2)]
    ranks: Annotated[list[Rank], Field(max_length=10)]


class SearchInfo(_Strict):
    way: Literal["Einfache Suche, 10 Passagen, keine Nachsuche"]
    state: Literal["ausstehend", "ausgeführt", "nicht ermittelt"]
    index_schema: str | None
    index_revision: Count | None
    runs: list[SearchRun]


class PositionBlock(_Strict):
    position: Code
    current: bool
    elements: list[Element]


class PairBlock(_Strict):
    positions: list[Code]
    elements: list[Element]


class EvidenceAnswer(_Strict):
    schema_: Literal["evidence-answer/1"] = Field(alias="schema")
    answer_id: Annotated[str, Field(pattern=ANSWER_ID)]
    revision: Positive
    created_at: str
    mode: Literal["Mock", "Wiedergabe", "LIVE"]
    model: Literal["ohne Modell"]
    question: Question
    search: SearchInfo
    positions: list[PositionBlock]
    pair: PairBlock | None
    notices: list[Notice]


# --------------------------------------------------------------------------- #
# The facts of the agent's search and of the model's order, each with its answer
# --------------------------------------------------------------------------- #

Money = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class Added(_Strict):
    approval: Annotated[str, Field(pattern=APPROVAL_ID)]
    found: Found


class SearchRank(_Strict):
    rank: Positive
    passage_id: Annotated[str, Field(pattern=PASSAGE_ID)]


class Search(_Strict):
    number: Count
    by: Literal["Einfache Suche", "Modell"]
    status: Literal["ranked", "refused_arguments", "refused_repeat", "refused_editions", "tool_error"]
    status_text: str
    ranks: Annotated[list[SearchRank], Field(max_length=10)]
    added: list[Added]

    @model_validator(mode="after")
    def _fixed(self) -> Search:
        if self.status_text != SEARCH_STATUS[self.status]:
            raise ValueError("a search's status text is the fixed one")
        if (self.number == 0) != (self.by == "Einfache Suche"):
            raise ValueError("search 0 is the simple search")
        return self


class Step(_Strict):
    number: Positive
    model: Annotated[str, Field(pattern=MODEL_ID)]
    input_tokens: Count | None
    output_tokens: Count | None
    cache_creation_input_tokens: Count | None
    cache_read_input_tokens: Count | None
    latency_ms: Count
    cost_usd: Money | None
    cost_basis: Literal["usage", "lokal, keine Kosten", "nicht messbar"]
    stop: Literal["end_turn", "tool_use", "max_tokens", "refusal", "other", "none"]

    @model_validator(mode="after")
    def _cost(self) -> Step:
        if self.cost_usd is not None and micro(self.cost_usd) is None:
            raise ValueError("an amount in whole micro-dollars")
        if (self.cost_basis == "nicht messbar") != (self.cost_usd is None):
            raise ValueError("a step without a measurable cost has none")
        return self


def _measured(steps: list[Step]) -> int:
    return sum(micro(s.cost_usd) or 0 for s in steps if s.cost_usd is not None)


class AgentFacts(_Strict):
    schema_: Literal["agent-search/1"] = Field(alias="schema")
    answer_id: Annotated[str, Field(pattern=ANSWER_ID)]
    run_id: Annotated[str, Field(pattern=r"^as-[0-9a-f]{16}$")]
    way: Literal["Agent: das Modell entscheidet über die Nachsuche"]
    route: Literal["claude", "local"] | None
    model: Annotated[str, Field(pattern=MODEL_ID)] | None
    searched_again: bool
    model_searches: Count
    model_requests: Count
    allowed_searches: Count
    searches: Annotated[list[Search], Field(max_length=10)]
    after: list[Added]
    steps: Annotated[list[Step], Field(max_length=10)]
    outcome: Literal[
        "finished", "searches_used", "not_configured", "search_model_unavailable", "search_unavailable",
        "budget", "timeout", "provider_error", "model_mismatch", "incomplete", "refused_by_model",
        "protocol_error",
    ]
    outcome_text: str
    technical: bool
    cost_usd: Money
    cost_complete: bool
    elapsed_ms: Count
    answer: EvidenceAnswer

    @model_validator(mode="after")
    def _facts(self) -> AgentFacts:
        by_model = [s for s in self.searches if s.by == "Modell"]
        rules = (
            (self.outcome_text == OUTCOMES[self.outcome], "an outcome's text is the fixed one"),
            (self.technical == (self.outcome in TECHNICAL), "technical follows the outcome"),
            (self.answer.answer_id == self.answer_id, "the facts are of the answer beside them"),
            (self.model_requests == len(by_model), "the model's search requests are counted"),
            (self.model_requests <= self.allowed_searches, "no more requests than allowed"),
            (self.model_searches == len([s for s in by_model if s.status == "ranked"]), "only searches that ran"),
            (self.searched_again == (self.model_searches > 0), "searched again means a model search that ran"),
            (self.cost_complete == all(s.cost_usd is not None for s in self.steps), "complete only when measured"),
            (micro(self.cost_usd) == _measured(self.steps), "the total is the measured steps' sum"),
        )
        for holds, rule in rules:
            if not holds:
                raise ValueError(rule)
        return self


class OrderFacts(_Strict):
    schema_: Literal["evidence-order/1"] = Field(alias="schema")
    answer_id: Annotated[str, Field(pattern=ANSWER_ID)]
    run_id: Annotated[str, Field(pattern=r"^eo-[0-9a-f]{16}$")]
    route: Literal["claude", "local"] | None
    model: Annotated[str, Field(pattern=MODEL_ID)] | None
    origin: Literal["model", "fixed"]
    origin_text: str
    status: Literal[
        "ordered", "nothing_to_order", "not_configured", "budget", "timeout", "late", "provider_error",
        "model_mismatch", "refused_by_model", "incomplete", "not_a_permutation", "protocol_error",
    ]
    status_text: str
    technical: bool
    groups: Count
    moved: Count
    steps: Annotated[list[Step], Field(max_length=1)]
    cost_usd: Money
    cost_complete: bool
    elapsed_ms: Count
    content_sha256: Sha
    answer: EvidenceAnswer

    @model_validator(mode="after")
    def _facts(self) -> OrderFacts:
        rules = (
            (self.status_text == ORDER_STATUS[self.status], "a status's text is the fixed one"),
            (self.origin_text == ORIGINS[self.origin], "an origin's text is the fixed one"),
            ((self.origin == "model") == (self.status == "ordered"), "only an ordering is the model's"),
            (self.technical == (self.status in ORDER_TECHNICAL), "technical follows the status"),
            (self.moved <= self.groups and (self.origin == "model" or self.moved == 0), "moved groups are counted"),
            (self.answer.answer_id == self.answer_id, "the facts are of the answer beside them"),
            (self.cost_complete == all(s.cost_usd is not None for s in self.steps), "complete only when measured"),
            (micro(self.cost_usd) == _measured(self.steps), "the total is the measured step's"),
        )
        for holds, rule in rules:
            if not holds:
                raise ValueError(rule)
        return self


READERS = {"answer": EvidenceAnswer, "search": EvidenceAnswer, "agent": AgentFacts, "order": OrderFacts}


def read(step: str, body: object) -> None:
    """Check one stored body of a product page's run (``answer``, ``search``, ``agent`` or ``order``)
    against the shape of 20 December 2026; raise ``pydantic.ValidationError`` when it is not one."""
    READERS[step].model_validate(body)

