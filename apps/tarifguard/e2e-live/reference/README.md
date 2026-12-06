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

`decimal_point_pt` is where the crop prints the decimal point of «16.6», measured in the crop's
own pixels on 2026-12-06: inside the word box of «16.6» the columns that carry ink (a pixel
darker than 200 of 255) form four runs, the digits 1 and 6, the point, and the digit 6. The
point's ink is 3 x 3 pixels (x 140.40 to 141.38, y 92.29 to 93.27 points), with 3 blank columns
on either side. The strip the test reads is that ink with a quarter of a point to its left and
right, over the height of the word.

## What the comparison accepts

The test screenshots the band as the browser displays it (the console's marks hidden), scales each
reference region to the displayed size and takes the best correlation within 3 pixels, in quarter
pixels. A region passes at 0.75 (the row) or 0.85 (a word), and must show at least half the
reference's contrast.

A word's picture hardly changes when its decimal point goes: with the point erased «16.6» reads
166 and still fits the reference at 0.93 (the independent review of 2026-12-06 showed this). So
the point is asked for by itself: its strip, placed where the word «16.6» was found and compared
pixel for pixel without a search of its own, must fit the reference at 0.8. The strip also holds
the edges of the digits beside the point, so its contrast says nothing and is not asked.

Measured on 2026-12-06 with page images rendered from the pinned PDF and served to the console in
place of the API's (Chromium of Playwright 1.61.1, viewport 1280 x 900, 1.22 displayed pixels per
point):

| Page image served | Row | «16.6» | Its decimal point | «4700.00» | «Auftragstaxe» | «Ausgabe vom 1. Juli 2026» | Verdict |
|---|---|---|---|---|---|---|---|
| Page 25 at 110 dpi (what the Analyst API renders) | 0.849 | 0.968 | 0.984 | 0.962 | 0.956 | 0.965 | passes |
| Page 25 at 220 dpi | 0.975 | 0.985 | 0.930 | 0.973 | 0.967 | 0.977 | passes |
| Page 25 at 150 dpi | 0.832 | 0.989 | 0.945 | 0.980 | 0.980 | 0.970 | passes |
| Page 25 at 90 dpi | 0.789 | 0.888 | 0.933 | 0.915 | 0.925 | 0.952 | passes |
| Page 25 at 72 dpi | 0.708 | 0.922 | 0.772 | 0.884 | 0.915 | 0.897 | fails (row, point) |
| Page 25 at 55 dpi | 0.670 | 0.638 | 0.014 | 0.629 | 0.675 | 0.831 | fails |
| Page 25 at 40 dpi | 0.483 | 0.471 | not measured | 0.431 | 0.251 | 0.729 | fails |
| Page 11 at 110 dpi (another table page) | 0.518 | 0.412 | 0.390 | 0.740 | 0.515 | 0.965 | fails |
| Page 26 at 110 dpi | 0.661 | 0.325 | 0 | 0.694 | 0.388 | 0.965 | fails |
| White 1 x 1 PNG (the mocked API's stand-in) | 0 | 0 | 0 | 0 | 0 | 0 | fails (blank) |
| Page 25 at 110 dpi, the decimal point of «16.6» erased | 0.849 | 0.932 | 0 | 0.962 | 0.956 | 0.965 | fails (point) |
| Page 25 at 220 dpi, the decimal point of «16.6» erased | 0.975 | 0.958 | 0 | 0.973 | 0.967 | 0.977 | fails (point) |

Every page of the file carries the same header, so the header says which edition, not which page.
The point is erased with a white square over its ink and a quarter of a point around it (3 x 3
pixels at 110 dpi); nothing else of the page changes.

The page is compared with the console's marks hidden: they are an overlay, not the original.
Three further checks cover them. The nearest mark must lie within 2 points of the box pdftotext
gives for «16.6» (measured: 0.02). The words the journey reads in the row, «16.6», «4700.00» and
«Auftragstaxe», are read once more as a person sees them, with the marks shown, each in its
whole word box as pdftotext gives it, where it must reach 0.85 and half the reference's contrast:
a frame or a fill that a mark lays on a word counts against it. And the mark over the value must
be painted: the mean difference between the marks shown and hidden, over the box of «16.6» and
the 2 pixels around it where a frame lies, must reach 2 grey levels.

| Marks on the page | «16.6» | «4700.00» | «Auftragstaxe» (not marked) | Painted at the value | Verdict |
|---|---|---|---|---|---|
| The console's: translucent, framed around the box (since 2026-12-06) | 0.930 | 0.953 | 0.957 | 32 | passes |
| Translucent, a 2 pixel border inside the box (the console before) | 0.619 | 0.727 | 0.957 | 22 | fails |
| Opaque white | 0.205 | 0.232 | 0.957 | 72 | fails (too little contrast) |
| Opaque white over «4700.00» alone | 0.930 | 0.232 | 0.957 | 32 | fails |
| Not painted (`visibility: hidden`: the marks keep their place) | 0.938 | 0.957 | 0.957 | 0 | fails (nothing highlighted) |
| The frame alone, without the tint | 0.929 | 0.952 | 0.957 | 25 | passes |
| The tint alone, without the frame | 0.936 | 0.955 | 0.957 | 7 | passes |

The second row is a defect this check found on the real installation on 2026-12-06: the page was
authentic and readable, but the mark's border lay on the top of the digits and on the leading «1»
of the very value it points to. A first version of the check read only the inside of the mark
(0.937) and missed it; the enlarged screenshots showed it. Until the review of that day the value
alone was read under its mark, in the mark's own box (0.928, 0.621 and 0.202 for the first three
rows); the review showed that a hidden position number and marks that are not painted passed.
The old value «21.6» is marked too but not asked for: its word alone fits the reference at 0.88
at 110 dpi with or without a mark, too near 0.85 to tell a mark's effect from the rendering's.

The Analyst image's poppler (25.03.0) renders page 25 at 110 dpi to the same bytes as the 26.02.0
used here (SHA-256 `8db6cc13...`), checked in a container without network.

The controls run without a live stack (`e2e/original-page-control.spec.ts`): the white 1 x 1 page
image fails the check (everywhere, CI included), it fails while the original's hash passes, the
page rendered from the pinned PDF passes with the console's marks on it and fails once its marks
are made opaque, and the same page fails with the decimal point of «16.6» erased, with an opaque
mark over «4700.00» alone and with marks that are not painted. All but the first need the pinned
PDF on the machine and are skipped by name without it.

What the comparison does not do: it compares pictures and reads no characters. It is calibrated
against the alterations in the two tables; another digit in place of one of «16.6» was not tried.

Known gaps, open since the recheck of 2026-12-06 (`docs/evidence/2026-12-06-change-analyst-4700-real.md`,
findings a to c): the decimal point is read with the marks hidden only, so a mark that covers the point
alone would pass; the frame of the neighbouring mark over «21.6» reaches into the area in which the
highlight of «16.6» is measured, so the value's own mark could be missing while the measure stays above
2; and at a display size other than the test's (1.22 pixels per point) the point's strip can be placed
wrongly and fail on an authentic page.

## When to remake it

Only when the manifest pins another amendment file. A change of the console's layout or of the
API's rendering that makes the test fail is a finding, not a reason to remake the reference.
