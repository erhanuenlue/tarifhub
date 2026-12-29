# Development tooling for agents

The diagnostic and drawing tools that are installed and used beside the product code. Read a tool's section before you
run it. Machine facts are Erhan's macOS host as set up on 2026-11-22. AGENTS.md binds every tool unchanged: the freeze
line, the `.env*` rule and the budget decision for paid calls. Agents never read `tools/commentary_rag/local/` (AGENTS.md,
Hard rules): a tool may write its output there, and output that an agent must read goes to a folder outside the repository.

## Phoenix (tracing demonstration)

- **Executable:** an installed Phoenix 20.26 (here the one installed with the CAS harness), started by
  `tools/commentary_rag/phoenix_serve.sh` with `PHOENIX_PYTHON` naming its Python: an empty environment, TarifHub's own
  git-ignored storage in `tools/commentary_rag/local/phoenix`, loopback only on port 6016, gRPC receiver, telemetry,
  agent assistant and server-side bash off.
- **Demo:** `tools/commentary_rag/trace_demo.py` (command in the pilot README). The spans carry decisions, counts, elapsed
  times and hash prefixes, never question, passage, query or answer text and never a cost. The ledgers stay the spending
  record; a trace is not evidence of spending.

## pdfplumber (diagnostic only)

`tools/commentary_rag/layout_probe.py` runs in an ephemeral environment (`uv run --no-project --with pdfplumber==0.11.11 ...`);
pdfplumber is in no lockfile. Crops go to the git-ignored `tools/commentary_rag/local/`. The frozen corpus (`pdftotext`)
and its results stay as they are; findings are in `docs/evidence/2026-11-22-pdfplumber-layout-probe.md`.

## pytest-socket (pilot suite)

In the ingestion `dev` extra; only `tools/commentary_rag/conftest.py` enables it, around every pilot test (Unix sockets
allowed). Never add `--disable-socket` to a shared configuration: the ingestion PostgreSQL legs need network.

## diagram-design (CAS project diagrams)

- **Convention, until 28 December 2026:** every new or revised CAS project diagram is drawn with the official `cathrynlavery/diagram-design`
  Claude plugin. Keep the editable HTML source beside the exported SVG in `docs/diagrams/` (`<name>.html`, `<name>.svg`). Export
  the SVG with the plugin's own procedure and `--system-fonts`, then run `python3 tools/embed_diagram_fonts.py docs/diagrams/<name>.svg`:
  it writes the three open fonts of `docs/diagrams/fonts/` into the file, so nothing loads from the network and every reader sees the
  same letters. The canvas is 960 wide with its own light ground, and no text is under 11 pixels. Verify every label against the
  documentation and the code, and look at the SVG as an image 900 pixels wide, on a light and on a dark page, before use. The drawings
  made before 27 December 2026 keep their form. Delivered reports and their figures stay as they are.
- **Pin:** commit `d7b0176` (version 2.6.170), installed at user scope from the local checkout
  `~/.local/share/claude-plugins-pinned/diagram-design`. A session that cannot load the plugin reads
  `skills/diagram-design/SKILL.md` from that checkout and says so. The skin is the plugin's default until Erhan chooses another.
- **Inherited drawings:** the drawings of the base `530f850` (the `.eraser` files in `docs/diagrams/` with their `.svg`,
  and `docs/img/diagrams/`) stay as they are, byte for byte. A new or revised drawing uses `tools/drawings/` (next section),
  diagram-design or Archify, never eraser.io.

## Drawings of the AI steps (tools/drawings)

- **What:** six pictures in `docs/diagrams/` (`ai-pipeline`, `pdf-to-vector`, `agent-decision`, `judge-models`,
  `released-statements`, `agent-equal-passages`) and the two of the pipeline notebook (`schritte`, `datenmodell`). One
  script per picture holds its layout, `kit.py` the common look: a white ground, blue for the one thing to see, Inter for
  words and JetBrains Mono for values, no text under 13 pixels, 960 wide. A solid tile is code, a dashed one a language model.
  Both fonts lie in `tools/drawings/fonts/` with their licences.
- **Figures:** `evidence.py` reads every figure and quotation of a picture again from its evidence file. A figure
  without evidence, or one that differs, is a finding, and nothing is written.
  The finished picture is read back as well: the order of its texts, so that no two figures change places, and
  what its points, boxes and curves show (`readback.py`). `layouts.json` holds a checksum of each layout that was
  looked at: a text or a mark at another place is a finding until somebody has looked at the picture again.
- **Commands,** from the repository root; uv fetches fonttools and brotli for the run, no service depends on them:

  ```bash
  uv run --python 3.12 --no-project --with-requirements tools/drawings/requirements.txt python tools/drawings/draw.py            # write the eight files
  uv run --python 3.12 --no-project --with-requirements tools/drawings/requirements.txt python tools/drawings/draw.py --check    # write nothing, exit 1 on a finding
  uv run --python 3.12 --no-project --with-requirements tools/drawings/requirements.txt python -m unittest tools/test_drawings.py
  ```

- **After a change** look at the picture as an image 900 pixels wide, on a white and on a dark page. The notebook shows
  PNG copies: `node tools/drawings/png.mjs` makes them, and the stored output of its cell takes the same file.

## Archify (interactive request-path drawing)

- **What:** a Claude Code skill that renders a JSON description of a diagram into one self-contained, interactive HTML
  page (light and dark theme, its own viewer and licence notices inside the file).
- **Version and place:** 3.3.5, installed as a user skill in `~/.claude/skills/archify/` (`package.json` and the
  page's `generator` meta tag both name 3.3.5).
- **Use in this repository:** one drawing, the Change Analyst request path: the source
  `docs/diagrams/change-analyst-request-path.workflow.json`, the page `change-analyst-request-path.html` and the README image
  `change-analyst-request-path.png` beside them.
- **Regenerate:** edit the JSON, check it with
  `node ~/.claude/skills/archify/bin/archify.mjs validate workflow docs/diagrams/change-analyst-request-path.workflow.json --quality showcase --repo-root .`,
  then write the page with
  `node ~/.claude/skills/archify/bin/archify.mjs finalize workflow docs/diagrams/change-analyst-request-path.workflow.json docs/diagrams/change-analyst-request-path.html --quality showcase --repo-root . --json`,
  both from the repository root. Check both themes of the new page, then renew the PNG (next point).
- **PNG:** the README image is the page's own export "SVG · Light", rendered by Playwright's Chromium at 847 x 652 CSS
  pixels with device scale 2 and cut to the band from y = 32 to y = 594 (1694 x 1124 pixels, light theme). It needs the
  console's dependencies once: `(cd apps/tarifguard && npm ci && npx playwright install chromium)`. Then, from the
  repository root:

  ```bash
  OUT=docs/diagrams/change-analyst-request-path.png node - <<'EOF'
  const { chromium } = require('./apps/tarifguard/node_modules/playwright');
  (async () => {
    const browser = await chromium.launch();
    const viewer = await browser.newPage({ viewport: { width: 1440, height: 900 }, colorScheme: 'light' });
    await viewer.goto('file://' + process.cwd() + '/docs/diagrams/change-analyst-request-path.html');
    await viewer.click('#btn-export');
    const [download] = await Promise.all([viewer.waitForEvent('download'), viewer.click('#export-menu [data-format="svg-light"]')]);
    const svg = require('path').join(require('os').tmpdir(), 'change-analyst-request-path-light.svg');
    await download.saveAs(svg);
    const page = await browser.newPage({ viewport: { width: 847, height: 652 }, deviceScaleFactor: 2 });
    await page.goto('file://' + svg);
    await page.screenshot({ path: process.env.OUT, clip: { x: 0, y: 32, width: 847, height: 562 } });
    await browser.close();
  })();
  EOF
  ```

  Run on 2026-12-12 on macOS with Playwright 1.61.1 against the committed page, it wrote a file with the same SHA-256 as
  the committed PNG. The temporary SVG needs its `.svg` name: saved without it, Chromium renders a different image. The
  CLI's `export-svg` gives the same layout but paler node fills and label chips without a border, so it is not this route.

## LiteParse with OCRia-nano-1 (diagnostic only, opt-in)

- **Tool:** `tools/commentary_rag/liteparse_ocr.py`, a standalone diagnostic like the layout probe: the pilot never
  imports it, and liteparse is in no lockfile, service environment or image. It runs in an ephemeral environment with an
  exact pin, `uv run --no-project --with liteparse==2.21.4 python tools/commentary_rag/liteparse_ocr.py`; another
  liteparse release stops both commands (exit 2).
- **Commands:** `parse` never downloads a model. `pull` is the only command that downloads: OCRia-nano-1 (`ocria-nano`
  1.0.0), macOS arm64 only, sixteen pinned files that must each match their SHA-256.
- **Backend:** always named, `--ocr-backend ocria-nano` or `--ocr-backend none`; there is no default.
- **Input:** the PDF that `--edition` or `--source-id` names must be the only one it names and must match its manifest's SHA-256.
- **Output:** the JSON report goes to stdout only. Write each report into a new folder, so that a repeat cannot overwrite
  an earlier one. A refused run, or one with an `[ocr]` failure line, prints no report and exits 1.
- **Environment:** any `DYLD_*`, `LD_*`, `PDFIUM_*`, `ORT_*` or `LITEPARSE_*` variable (but `LITEPARSE_MODEL_DIR`) is
  refused before liteparse is imported. A parse needs a writable temporary directory.
- **Licence:** the weights are under the OCRia-nano-1 Model License (a modified OpenRAIL-M; pulling accepts it), which
  restricts use except for Research Purposes such as evaluating the model. Treat the weights and their output as
  evaluation material: they stay out of the corpus and out of any product path until Erhan decides otherwise.
- **Local material:** model files, renders, parser output and scores stay in scratch or git-ignored folders; none is committed.
- **Accepted limits:** the long form (temporary files, signals, model directory, network, manifest checks) is this file
  at commit `c77c91a`: `git show c77c91a:docs/agents/dev-tooling.md`.
