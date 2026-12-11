# tarifhub: Architecture Documentation

**Tariff harmonisation with model-proposed fields above a deterministic freeze line, one versioned tariff API below it.**

This site documents tarifhub: the platform of the inherited base (commit `530f850`, 3 July 2026) and the Change Analyst that the FFHS CAS AI Engineering project builds on top of it. The source code is in the public Git repository at [github.com/erhanuenlue/tarifhub](https://github.com/erhanuenlue/tarifhub).

- Start with [Introduction & Goals](arc42/01-introduction-goals.md), then the [Solution Strategy](arc42/04-solution-strategy.md), then the [Decisions](arc42/09-architecture-decisions.md).
- ADR-001 to ADR-019 and the evidence pages up to 3 July 2026 belong to the inherited base; ADR-020 to ADR-036 and the evidence pages from 27 October 2026 on belong to the CAS AI Engineering project.

*The one rule that defines this system: no AI computes or mutates a billing value at serve time.*
