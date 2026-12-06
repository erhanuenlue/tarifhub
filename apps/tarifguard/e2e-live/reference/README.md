# Reference crop: page 25 of the amendment of 1 July 2026

`amendment-2026-07-01-p25-band.png` is the trusted picture the live 4700.00 journey compares the
displayed page with (`../original-page.ts`, `../change-analyst-4700.live.spec.ts`). It shows the
top band of page 25 of the BAG's amendment to Annex 3 KLV: the header «Ausgabe vom 1. Juli 2026»,
the column heads and the row of 4700.00 «Auftragstaxe» with the tax points 21.6 (struck through)
and 16.6.

## Source

| | |
|---|---|
| Document | `Anhang 3 KLV AL Änderungen_01.07.2026.pdf` (210 pages, A4), public, BAG |
| Source URL | <https://www.bag.admin.ch/dam/de/sd-web/FZbkfHKvmCuc/Anhang%203%20KLV%20AL%20%C3%84nderungen_01.07.2026.pdf> |
| SHA-256 of the PDF | `ea19b151280ec1e64c167491b6f331d3c05258729ac320bd4f768062113f8441` (the pin of `data/manifests/bag-al.json`, recomputed on the local file before rendering) |
| SHA-256 of the crop | `116460162b0e7c0d21607ebf25bec6bf0eb7e57d027a1abd4c562518008d1163` |

The PDF itself is not committed. Only this band of one page is, as a test fixture.

## How it was produced (2026-12-06)

```bash
PDF="data/raw/bag/al/2026-07-01/Anhang 3 KLV AL Änderungen_01.07.2026.pdf"
shasum -a 256 "$PDF"        # ea19b151...8441
pdftoppm -f 25 -l 25 -r 220 -x 152 -y 92 -W 1514 -H 226 -png -singlefile "$PDF" amendment-2026-07-01-p25-band
pdftotext -bbox -f 25 -l 25 "$PDF" page-25.html   # the word boxes, in PDF points
```

poppler 26.02.0 on macOS. The crop is 1514 x 226 pixels at 220 dpi, from pixel (152, 92): in PDF
points, x 49.7 to 545.2 and y 30.1 to 104.1 of a page of 595.32 x 841.92.

`amendment-2026-07-01-p25-band.json` records the same facts for the test, with the regions it
compares (`regions_pt`) and the word boxes pdftotext reported (`words_pt`). The regions were set by
hand from those word boxes and from the table's rules measured in the crop: the row with its rules
(y 83.0 to 98.4), and the words «4700.00», «16.6» and «Auftragstaxe» between the rules. Nothing in
it comes from the Change Analyst.

## What the comparison accepts

The test screenshots the band as the browser displays it (the console's marks hidden), scales each
reference region to the displayed size and takes the best correlation within 3 pixels, in quarter
pixels. A region passes at 0.75 (the row) or 0.85 (a word), and must show at least half the
reference's contrast. Measured on 2026-12-06 with page images rendered from the pinned PDF and
served to the console in place of the API's (Chromium of Playwright 1.61.1, viewport 1280 x 900,
1.22 displayed pixels per point):

| Page image served | Row | «16.6» | «4700.00» | «Auftragstaxe» | «Ausgabe vom 1. Juli 2026» | Verdict |
|---|---|---|---|---|---|---|
| Page 25 at 110 dpi (what the Analyst API renders) | 0.849 | 0.968 | 0.962 | 0.956 | 0.965 | passes |
| Page 25 at 220 dpi | 0.975 | 0.985 | 0.973 | 0.967 | 0.977 | passes |
| Page 25 at 72 dpi | 0.708 | 0.922 | 0.884 | 0.915 | 0.897 | fails (row) |
| Page 25 at 55 dpi | 0.670 | 0.638 | 0.629 | 0.675 | 0.831 | fails |
| Page 25 at 40 dpi | 0.483 | 0.471 | 0.431 | 0.251 | 0.729 | fails |
| Page 11 at 110 dpi (another table page) | 0.518 | 0.412 | 0.740 | 0.515 | 0.965 | fails |
| Page 26 at 110 dpi | 0.661 | 0.325 | 0.694 | 0.388 | 0.965 | fails |
| White 1 x 1 PNG (the mocked API's stand-in) | 0 | 0 | 0 | 0 | 0 | fails (blank) |

Every page of the file carries the same header, so the header says which edition, not which page.

The page is compared with the console's marks hidden: they are an overlay, not the original. Two
further checks cover them. The nearest mark must lie within 2 points of the box pdftotext gives
for «16.6» (measured: 0.02). And the value is read once more as a person sees it, with the marks
shown, in the whole box of the nearest mark, its frame included, where it must reach 0.85 and
half the reference's contrast:

| Mark over «16.6» | Match | Contrast (reference 46) | Verdict |
|---|---|---|---|
| Translucent, framed around the box (the console since 2026-12-06) | 0.928 | 35 | passes |
| Translucent, a 2 pixel border inside the box (the console before) | 0.621 | 28 | fails |
| Opaque white (the control) | 0.202 | 10 | fails (too little contrast) |

The second row is a defect this check found on the real installation on 2026-12-06: the page was
authentic and readable, but the mark's border lay on the top of the digits and on the leading «1»
of the very value it points to. A first version of the check read only the inside of the mark
(0.937) and missed it; the enlarged screenshots showed it.
The Analyst image's poppler (25.03.0) renders page 25 at 110 dpi to the same bytes as the 26.02.0
used here (SHA-256 `8db6cc13...`), checked in a container without network.

The controls run without a live stack (`e2e/original-page-control.spec.ts`): the white 1 x 1 page
image fails the check (everywhere, CI included), it fails while the original's hash passes, the
page rendered from the pinned PDF passes with the console's marks on it, and the same page fails
once its mark is made opaque. The last three need the pinned PDF on the machine and are skipped
by name without it.

## When to remake it

Only when the manifest pins another amendment file. A change of the console's layout or of the
API's rendering that makes the test fail is a finding, not a reason to remake the reference.
