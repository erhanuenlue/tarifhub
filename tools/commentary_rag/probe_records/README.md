# Probe records: the build of the Z3 training input

This folder rebuilds `finetune-probe/derived/records.json` (SHA-256
`f7055d0197e08eb13509485bdc8f35d875baa55cde996da927e4f64dadd794df`), the input of the Z3 change
extractor, its LoRA experiment (`docs/evidence/2026-12-03-z3-change-extractor.md`) and the frozen
split (`../split/`). The probe of 1 December 2026 built the file outside this repository with
four scripts; they are vendored here and run unchanged by `build_records.py`.

The records hold every commentary sentence that names a position code, those of the test
editions included. The build therefore writes only to a folder outside every git work tree,
prints file names and SHA-256 values only, and keeps each script's own output in `<out>/logs/`.
Never commit, print or summarise anything under `<out>`.

## Rebuild from a fresh clone

Needs the ingestion environment (it locks `openpyxl`) and poppler's `pdftotext` on `PATH`. No
model, no key, no paid call. `fetch` downloads the 53 public BAG documents of `inputs.json` and
refuses any file whose bytes are not the pinned ones.

```bash
uv sync --project services/ingestion --frozen --extra dev
uv run --project services/ingestion --no-sync python tools/commentary_rag/probe_records/build_records.py fetch --raw "${TMPDIR:-/tmp}/tarifhub-probe-raw"
uv run --project services/ingestion --no-sync python tools/commentary_rag/probe_records/build_records.py build --raw "${TMPDIR:-/tmp}/tarifhub-probe-raw" --out "${TMPDIR:-/tmp}/tarifhub-records-build"
python3 -I tools/commentary_rag/split/freeze_split.py verify
python3 -I tools/commentary_rag/extractor_dataset.py build --records "${TMPDIR:-/tmp}/tarifhub-records-build/records.json" --out "${TMPDIR:-/tmp}/tarifhub-records-data"
shasum -a 256 "${TMPDIR:-/tmp}"/tarifhub-records-data/*
```

`build` accepts `--raw` more than once and takes each document from the first folder that holds
`<edition>/<name>`: a clone whose `data/raw/bag/al/` was filled from the committed manifests
can give that folder first and the `fetch` folder second. `build` exits with 1 when
`records.json` is not the pinned file, and prints, for each step's output, whether it equals the
probe's:

| File (in `<out>`) | Written by | SHA-256 in the probe |
|---|---|---|
| `workbook-diff.json` | `workbook_diff.py` | `a172cec7c2c8ec88458a3d0a4b3815270073ba7b890fbecf247673e432eebe18`; canonical form `67bbf7b7eaabb0e19fccb6022b6c65eba65494156957759578b2856624a73694` |
| `amendment-sheets.json` | `probe_sheets.py` | `be1ad2a5f27908aa05cfbafcca82792ee60f3066cf388a855904e6524f5195fe` |
| `commentary-mentions.json` | `commentary_mentions.py` | `eb54b3f4b940ce4f9820027eccd5ea8d7e0d11d13ae321d04a5193de49cc1338` |
| `records.json` | `count_records.py` | `f7055d0197e08eb13509485bdc8f35d875baa55cde996da927e4f64dadd794df` |
| `counts.json` | `count_records.py` | `d970582fff6da810659c8c06f8a19abbe5e5b909fa53756a9200107ab9a20c73` |

`workbook_diff.py` builds the object `designation_to` from a set, so its key order follows the
interpreter's string hash seed and the bytes of `workbook-diff.json` change from run to run (no
later step reads that object). It is compared in canonical form: keys sorted, no whitespace,
UTF-8. The dataset step then gives the files the evidence document states: `train.jsonl`
`74d949b3…89d1`, `dev.jsonl` `ec19f0fd…456c`, `counts.json` `cb616ca9…40fc`.

### Run of 12 December 2026 (this Mac)

From the 53 documents downloaded that day by `fetch` (all 53 served the pinned bytes), and again
from the probe's own downloads of 1 December: `records.json`, `commentary-mentions.json`,
`amendment-sheets.json` and `counts.json` equal to the probe byte for byte, `workbook-diff.json`
equal in canonical form; `freeze_split.py verify` passed; `extractor_dataset.py build` gave the
three hashes above. Environment: Python 3.13.12 (the ingestion environment), openpyxl 3.1.5,
pdftotext (poppler) 26.02.0. The probe's own Python, openpyxl and poppler versions were not
recorded.

## The build after this one

The author's hand check found four causes of wrong labels in these scripts and in rule R
(issue #257). The scripts stay as they are, because V1, V2 and the frozen split were made from
their output. `../extractor_records.py` reads the same 53 documents without these causes and
leaves the sections of the test families out before it cuts a sentence:

```bash
scripts/analyst python tools/commentary_rag/extractor_records.py build --raw "${TMPDIR:-/tmp}/tarifhub-probe-raw" --out "${TMPDIR:-/tmp}/tarifhub-records-next"
```

It prints counts and row numbers, never a sentence. Nothing is trained on its records: its
sentences need a split version and marks of their own first.

**Limits of the build above** (decided 12 December 2026, #139; accepted, not planned):

- A folder named `LOCAL` (or another case alias of `local/`) on a case-insensitive file system passes the `--raw` check, which compares path strings.
- A `--raw` symlink pointing into `local/` is checked by its link name; entries under it are looked up before the file-level check refuses an input that resolves there.
- `fetch` checks its destination folder only; an edition subfolder that is a symlink into a git work tree is not caught.
- On native Windows the scripts' text-mode writes end lines with CRLF, so `records.json` does not hash to the pin; the scripts stay unchanged and Windows is not supported. The build has run on macOS only; Linux was not tried.

## The originals and what changed

The originals are in `finetune-probe/scripts/` of the CAS delivery folder of 30 November 2026
(not in any repository). The chain is the four scripts below; the folder's nine other scripts
(probes, model download and timing) are not part of it and are not vendored.

| Script | SHA-256 of the original | Here |
|---|---|---|
| `workbook_diff.py` | `bb0d7e2e60b5222d20d43af4886219f94e1938a1c1ad4774fdddfa83bd1a16dc` | byte for byte |
| `probe_sheets.py` | `1d26016b502d0742039f06b4f49fedb268d4e0368484b77ed5259b8508084cc4` | byte for byte |
| `commentary_mentions.py` | `267f55ab02921a22ff228443d60aacdc9bfd1eaf782f836e5f40ac2aa3f95c24` | byte for byte |
| `count_records.py` | `064d451578678c9e98644eec4957b07be9b87a229a43c8f6bcde0a25ea46da78` | one line added (`# ruff: noqa: E731, E741`, for the CI lint), now `23092dfc8f135ec098e7a1677eaf8957d7fcb7fc6727e2273facef10f368e16b` |

Every other change is in how they are run (`build_records.py`), not in the scripts:

- **Inputs.** The probe passed file paths on the command line; their order and pairing were
  recovered from its outputs and are fixed in `inputs.json` (full lists in edition order,
  amendment documents in the order `probe_sheets.py` read them, each commentary with the list
  pair it was labelled from). Each input is checked against its SHA-256 before any script runs:
  23 against the committed manifest named in `inputs.json`, 30 against the probe's download
  record (table below).
- **Layout.** The inputs are copied to `<out>/raw/<edition>/<name>` and every script runs from
  `<out>`, as the probe's ran from its own folder: `count_records.py` takes the amendment folder
  from the `raw/` part of each path. `count_records.py` gets `.` as its folder, so all outputs
  land in `<out>`.
- **Interpreter.** Each script runs as `python -I -X utf8`: isolated mode, and UTF-8 for the
  files it opens without an encoding (the probe ran on macOS, whose locale is UTF-8).
- **The amendment sheets.** `probe_sheets.py` writes compact JSON to stdout; the probe kept that
  output re-indented by one space, and the build does the same.
- **Output.** `--out` is refused inside this repository or any git work tree, and must be empty;
  so is the `fetch` folder, which receives the test editions' commentaries. A `--raw` folder
  under `tools/commentary_rag/local/` is refused before anything in it is read.
  A document effective from 2027 in the plan is refused before any file is read.

`test_probe_records.py` runs the chain on invented documents (a stub `pdftotext` passes plain
text through) and holds the vendored section rule and contents gate against the worked examples
of `z4/z4_count_2027.py`'s `mention_rows`.

## Inputs no committed manifest pins

All 16 commentaries, the six full lists from 1 January 2024 on and the amendment document of 1 July 2026 are
pinned by `data/manifests/` (`bag-al-commentaries-2021-2023.json`, `bag-al-2024-2025.json`,
`bag-al.json`). The 30 documents below are pinned by nothing in `data/manifests/`: their URL
and SHA-256 are the probe's download record of 1 December 2026 (page
<https://www.bag.admin.ch/de/analysenliste-al>), and `inputs.json` carries the same values for
this build only. Decided 12 December 2026 (#139): they stay out of `data/manifests/`, and this
listing is their record.

| Edition | Kind | File | URL | SHA-256 |
|---|---|---|---|---|
| 2021-01-01 | full list (xlsx) | 201201_AL2021_V2_Excel_DE.xlsx | <https://www.bag.admin.ch/dam/de/sd-web/MoSktsRnLy4g/201201_AL2021_V2_Excel_DE.xlsx> | `e4182efd22ca1579ba8eb02a1c3edc14f463d0c0c7a34c26331b141f2509961b` |
| 2021-02-01 | full list (xlsx) | 210201_AL2021_V2_Excel_DE.xlsx | <https://www.bag.admin.ch/dam/de/sd-web/nSHC8tFlEc4F/210201_AL2021_V2_Excel_DE.xlsx> | `c5a10a2c5031fc4dd0d7520a5cf5fd407a5b1d8edbe191e3d8236f34527901c8` |
| 2021-04-01 | full list (xlsx) | 210201_AL2021_V2_Excel_DE_def.xlsx | <https://www.bag.admin.ch/dam/de/sd-web/l-3HLynbHrAN/210201_AL2021_V2_Excel_DE_def.xlsx> | `ffccb9c4e7cb5083e0a1aacee2f3cc63819c9d0827356d18b1ad930116279d64` |
| 2021-07-01 | full list (xlsx) | analysenliste-vom-01.07.2021-in-excel-format.xlsx | <https://www.bag.admin.ch/dam/de/sd-web/-fs1o9S8Esxj/analysenliste-vom-01.07.2021-in-excel-format.xlsx> | `7ee0e603016fccd0aa768d6fdf445526b6abed306a500cb6047bded2d42c90b2` |
| 2022-02-01 | full list (xlsx) | klva-anhang3-gesamtliste-excel-01022022.xlsx | <https://www.bag.admin.ch/dam/de/sd-web/Gz5XlUtOXw51/klva-anhang3-gesamtliste-excel-01022022.xlsx> | `e7d696a9fb37c7a9bcb2cce588933e5edfc654fd1da7cc385ff23198617f437f` |
| 2022-08-01 | full list (xlsx) | gesamtliste_al_010822_korrigiert_excel.xlsx | <https://www.bag.admin.ch/dam/de/sd-web/rAsuc5kfjQ7V/gesamtliste_al_010822_korrigiert_excel.xlsx> | `bfc53ce60ff54b860c2c3a7671f78598600691ca4cbaafac293e7c9904bea1b0` |
| 2023-01-01 | full list (xlsx) | gesamliste_al_01012023_excel.xlsx | <https://www.bag.admin.ch/dam/de/sd-web/hqFFwI4a3RYu/gesamliste_al_01012023_excel.xlsx> | `bff7f020a5d5b3bff958f833c506a43cdd1cb730a57a0c93e9e060411ce9c62f` |
| 2023-03-01 | full list (xlsx) | gesamtliste_al_010323_excel.xlsx | <https://www.bag.admin.ch/dam/de/sd-web/4SQoHhIDhjFn/gesamtliste_al_010323_excel.xlsx> | `c1d1c6ea3bcaf22050d44513e26fd89ce51382fe8570e4e8762eeb1efd83886f` |
| 2023-07-01 | full list (xlsx) | gesamtliste_analysenliste_010723_excel.xlsx | <https://www.bag.admin.ch/dam/de/sd-web/AeeyoMMDnnLA/gesamtliste_analysenliste_010723_excel.xlsx> | `7fd80e8a1d569db0ecba9c8015c64601cc98ee10ef8dd4e6454bb9a9fcf846a5` |
| 2023-11-01 | full list (xlsx) | al-excel-per-01112023.xlsx | <https://www.bag.admin.ch/dam/de/sd-web/pfMLmRPJrtsC/al-excel-per-01112023.xlsx> | `2d5160df5944fe0a73d12bc6da5a3bc04ed0bf8bd047465ae145e4b8e080a4ef` |
| 2021-02-01 | amendment document | KLV Anhang 3_AL_Änderungen 01.02.2020_DE_EDI.pdf | <https://www.bag.admin.ch/dam/de/sd-web/mUP83RVouJsp/KLV%20Anhang%203_AL_%C3%84nderungen%2001.02.2020_DE_EDI.pdf> | `27348b7d66f9cb8b958330cd756a85c9b47f99e399c595ca79e7dfa88a5e2402` |
| 2021-02-01 | amendment document | Analysenliste_Änderungen per 01.02.2021_DE_prov.pdf | <https://www.bag.admin.ch/dam/de/sd-web/EFitDuvtMsIN/Analysenliste_%C3%84nderungen%20per%2001.02.2021_DE_prov.pdf> | `f0ce668e9157c6a4e6360116aca99eedd7776cdf95bda05c8ced7393484eb7e9` |
| 2021-02-01 | amendment document | Analysenliste, zusätzliche Änderungen per 01.02.2021_provisorisch.pdf | <https://www.bag.admin.ch/dam/de/sd-web/e8556TIORTjQ/Analysenliste%2C%20zus%C3%A4tzliche%20%C3%84nderungen%20per%2001.02.2021_provisorisch.pdf> | `565e75b0a0aea490bc700b376b0b3f4cc1be63189e66be9019538437035d5015` |
| 2021-04-01 | amendment document | KLV Anhang 3_AL_Änderungen 01.04.2021_DE_EDI_def.pdf | <https://www.bag.admin.ch/dam/de/sd-web/U1orCmfMMVnW/KLV%20Anhang%203_AL_%C3%84nderungen%2001.04.2021_DE_EDI_def.pdf> | `6c35762a909e3b834a5f486167bb0f530c31b11f4a4680f8fb548cc1dba09aea` |
| 2021-07-01 | amendment document | analysenliste-aenderungen-per-01.07.2021-prov-de-fr-it.pdf | <https://www.bag.admin.ch/dam/de/sd-web/Wj9TOOfLhfQl/analysenliste-aenderungen-per-01.07.2021-prov-de-fr-it.pdf> | `e6bfeb6a0640c90ee052feaf3952c16f4d8994b02e3c89741cef6da2ca1bf9b0` |
| 2021-07-01 | amendment document | analysenliste-aenderungen-per-01.07.2021-Mikrobiologie-prov-de-fr-it.pdf | <https://www.bag.admin.ch/dam/de/sd-web/mFol4jp7R7kj/analysenliste-aenderungen-per-01.07.2021-Mikrobiologie-prov-de-fr-it.pdf> | `5d183002c963dbd3b7578ee27e220833551cdfd9e4e62033d5482173dac9287c` |
| 2022-01-01 | amendment document | al-aenderungenper01012022.pdf | <https://www.bag.admin.ch/dam/de/sd-web/I4haG7w07OkW/al-aenderungenper01012022.pdf> | `72110163a24076ba7fa2258256015ddfd2859edba32cae9e97008effe2610f95` |
| 2022-02-01 | amendment document | al-aenderungenper01022022.pdf | <https://www.bag.admin.ch/dam/de/sd-web/8ZFNZzP1WKRt/al-aenderungenper01022022.pdf> | `18f901541ea545ebfdf5cc37f90f9760a6ce7cc830b01adb36f29f7c07a7a8a9` |
| 2022-07-01 | amendment document | al_aenderungen_020622_pdf.PDF | <https://www.bag.admin.ch/dam/de/sd-web/jtr1b1SGog1z/al_aenderungen_020622_pdf.PDF> | `6ba2a0731a19a2a3c75c03c95061446598b3f62754b7970b5491efd15bf65325` |
| 2022-08-01 | amendment document | aenderungen_al_per010822_def_pdf.PDF | <https://www.bag.admin.ch/dam/de/sd-web/4KaQOYWrdclj/aenderungen_al_per010822_def_pdf.PDF> | `a4867ffd23e1eb9afdacf26ce486e35860ef7795277b1cff57343dc4837ddc46` |
| 2023-01-01 | amendment document | alaenderungenper01012023.pdf | <https://www.bag.admin.ch/dam/de/sd-web/zQaAB-B586tL/alaenderungenper01012023.pdf> | `b69ec555ebd4c54de454d39209392940cddfbb2b8748fea8e9e8ef8596f7c87e` |
| 2023-01-01-urgent | amendment document | aldringendeanederungenper01012023.PDF | <https://www.bag.admin.ch/dam/de/sd-web/--DVQZeO0l1c/aldringendeanederungenper01012023.PDF> | `14c63bf6c54d482d6b95b3e5ad61384c511136e0d73156a8ee1a3b2ae888ee98` |
| 2023-03-01 | amendment document | klv_anh3_aenderungen_010323.pdf | <https://www.bag.admin.ch/dam/de/sd-web/Bdw4LOt4nuBU/klv_anh3_aenderungen_010323.pdf> | `c1c9f1c06d5e1100c6c6a21cc5ab14b39c1b4ae2284086480887407ec0d5e1ad` |
| 2023-07-01 | amendment document | aenderungen_anh3_010723.pdf | <https://www.bag.admin.ch/dam/de/sd-web/aMJlGD3s4ZFn/aenderungen_anh3_010723.pdf> | `44d9d0dd52bb2c7bde33cb5734e625615c7b7a1651d7550eb3a2add944ca569b` |
| 2023-11-01 | amendment document | aenderungen-al-01112023.pdf | <https://www.bag.admin.ch/dam/de/sd-web/4mTsFUwmbLw6/aenderungen-al-01112023.pdf> | `fa672cd874b244779e4219bd80def9826ef542709a3bb09279bc5702b311c972` |
| 2024-01-01 | amendment document | aenderungen_anh3_al_01012024.pdf | <https://www.bag.admin.ch/dam/de/sd-web/gyQ-N2FzzQWJ/aenderungen_anh3_al_01012024.pdf> | `e5a640fb50f89cdb77dd2bd911d90d08037d8ecfb15b8ebb51649dc6cc82315b` |
| 2024-07-01 | amendment document | al-aenderungen-01072024.pdf | <https://www.bag.admin.ch/dam/de/sd-web/WmjDJhokHfwT/al-aenderungen-01072024.pdf> | `8e16cf1c9981ef5c3beee9e50350d9c414ea495bdaaa7ddae4e1089d8ee5b0af` |
| 2025-01-01 | amendment document | vorpublikation-al-aend.1.1.2025.pdf | <https://www.bag.admin.ch/dam/de/sd-web/ItzXde0SAtSM/vorpublikation-al-aend.1.1.2025.pdf> | `6657acbd6f1bbb5b739e9055701dcd54eb1c8c3e0cfee7a755cf4095e57f93db` |
| 2025-07-01 | amendment document | Änderungen Anhang 3, Analysenliste vom 4. Juni 2025 per 1. Juli 2025.pdf | <https://www.bag.admin.ch/dam/de/sd-web/VshDF-B7kpq7/%C3%84nderungen%20Anhang%203%2C%20Analysenliste%20vom%204.%20Juni%202025%20per%201.%20Juli%202025.pdf> | `61aff0b44528e9890798b08dce803a0c1290e163ab2b42920c4891f129fc33c6` |
| 2026-01-01 | amendment document | KLV_Anhang_3_Änderungen_01.01.26.pdf | <https://www.bag.admin.ch/dam/de/sd-web/k78IrYplOzoI/KLV_Anhang_3_%C3%84nderungen_01.01.26.pdf> | `b8b511c2eb74cc74fd924ebac77cb48e34e062be00d4f57690c40e95c0faa887` |
