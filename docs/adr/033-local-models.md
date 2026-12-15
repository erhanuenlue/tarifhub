# ADR-033: Local models for the Change Analyst: Qwen3-4B-Instruct-2507, pinned rendering, a capped cloud reference

*Status: Proposed (kept deliberately: Qwen3-4B is in use, but its evidence is eight sentences and no cloud reference run is recorded; acceptance by Erhan open) · Date: 2026-12-02 · Decider: Erhan (+ analysis by a coding agent)*

## Context
Zwischenbericht 1 (Table 4) plans local Qwen3 models behind a LiteLLM gateway, with API models as the reference. [ADR-025](025-commentary-retrieval.md) chose no local generative model. The feasibility check of 1 and 2 December 2026 compared the locally available 4-bit Qwen3-4B-Instruct-2507 and Apertus-8B-Instruct-2509 on the same eight verified development sentences (P13) and tested the portability of the inference path (P12). It found that the rendering path changes the measured fields: Ollama's chat renderer and the template inside each GGUF gave different numbers, and Qwen's template writes an empty think block before a stored answer but not into the generation prompt, which broke the first adapter's JSON (P06).

## Decision
We run local generation and extraction on **Qwen3-4B-Instruct-2507**, with pinned artefacts and one rendering path:
- **Inference (Ollama):** `qwen3:4b-instruct-2507-q4_K_M`, GGUF blob sha256 `85e4a5b7…8b9`, source `Qwen/Qwen3-4B-Instruct-2507` revision `cdbee75f17c0`; natively on Metal for interactive use, in the Linux container for the standalone profile, both routed through LiteLLM with fixed routes (P12).
- **Training and the extractor's matched comparison (MLX):** `mlx-community/Qwen3-4B-Instruct-2507-4bit` revision `50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b`, mlx-lm 0.32.2.
- **Rendering:** one function builds every extractor prompt for training and generation (`tools/commentary_rag/change_extractor.py`, `render`), in the layout of the chat template of that MLX revision, vendored under `tools/commentary_rag/templates/` with SHA-256 `40c21f34cf67d8c760ef72f8ad3ae5afad514299d4b06e91dd9a8d705af7b541`. A test proves byte for byte that a training string is the generation prompt plus the target, think block included, and that both equal a jinja2 rendering of the pinned template ([ADR-034](034-change-extractor.md)).
- **Cloud reference:** a capped Claude reference run on the same development inputs, booked in its own ledger, before any claim that the local model is good enough. Erhan's budget of 2026-12-02: USD 200 in total for the remaining project model calls, of which USD 30 for immediate Claude development and demo runs.

We do not pursue Apertus-8B-Instruct-2509.

## Alternatives weighed
- **Apertus-8B-Instruct-2509:** weaker on every field measure of P13 (positions 3/9 against 6/9, art 0/9 against 3/9 in schema mode), slower (about 22 against 39 tokens/s) and larger (4.7 against 2.9 GB); its own GGUF template made it worse, not better.
- **Cloud model only:** every evaluation and demo run would cost money and need the network; Zwischenbericht 1 plans local models.
- **Ollama's chat renderer as the reference path:** it differs from the GGUF template and from the MLX tokenizer's template; a pinned template file with a byte-level test removes the ambiguity.
- **Cloud GPU training:** not needed; a LoRA seed trains locally in minutes (ADR-034). The limit is the data, not compute.

## Consequences
- (+) Free, offline local runs; pinned revisions and one rendering path for training, model selection and test.
- (+) A change of model, template or prompt is visible as a hash change in the Z3 freeze record (`tools/commentary_rag/extractor_h2_freeze.json`).
- (-) Changes the stated reason of ADR-025's rejected alternative; the cloud model stays the quality reference.
- (-) Container inference on a Mac is CPU only (P12: about 7 tokens/s); the standalone profile should point at a host-native endpoint where latency matters.
- (-) The P13 evidence is eight sentences with one greedy run each; revisit when a larger local model fits the M1 Pro or the cloud reference shows a gap the local model cannot close.

*2026-12-13: Superseded for the Docker part only. The route "in the Linux container for the standalone profile" was removed with the Compose installation ([ADR-030](030-change-analyst-api.md), addendum of 2026-12-13): the local model runs natively through Ollama on Metal only. The container measurement (P12: about 7 tokens/s on the CPU) stays as the reason. The pin stands: GGUF blob sha256 `85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9`. Everything else in this ADR stands.*

*2026-12-15: The revisit named above ("when a larger local model fits the M1 Pro") took place, and the decision is to keep Qwen3-4B. `qwen3.5:9b`, `gemma4:12b` and `gemma4:26b-a4b` (all Q4_K_M, GGUF, natively under Ollama) ran against it on three development questions with a rule fixed before the first run ([comparison of 2026-12-13](../evidence/2026-12-13-local-model-comparison.md)). All three fit the M1 Pro with 32 GB; no arm, Qwen3-4B included, meets the rule as written. `qwen3.5:9b` without thinking came closest: it misses the condition on schema-valid output in its first passes, and the condition on five seeds is open because three were run. This is a development measurement, not an evaluation result. Before a larger tag becomes the default, the adapter's token count must stop after one token: with `num_predict` 0 these tags generate a whole answer first. The status stays Proposed; everything else in this ADR stands.*
