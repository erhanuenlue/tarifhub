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

`value_glyphs_pt` lists the four characters of «16.6» with the ink of each, measured in the crop's
own pixels on 2026-12-06: inside the word box of «16.6» the columns that carry ink (a pixel
darker than 200 of 255) form four runs, the digits 1 and 6, the point, and the digit 6. The
point's ink is 3 x 3 pixels (x 140.40 to 141.38, y 92.29 to 93.27 points), with 3 blank columns
on either side. The strip the test reads for a character is its ink with a quarter of a point to
its left and right, over the height of the word. `other_digits_pt` names two digits the same file
prints elsewhere in the same type, measured the same way (the «8» of «1.8» in the first row of
page 26 and the last «0» of «4700.00» in this row): what a control puts in the place of a digit
of the value.

## What the comparison accepts

The test screenshots the band as the browser displays it (the console's marks hidden), takes each
reference region at the displayed size and takes the best correlation within 3 pixels, in quarter
pixels. A region passes at 0.75 (the row) or 0.85 (a word), and must show at least half the
reference's contrast. The reference is sampled from the region's corner on, one cell per
displayed pixel, and not stretched onto the region's rounded extent: the best fit is then a shift
of the page, and says where the page lies.

A word's picture hardly changes when one of its characters does: with the point erased «16.6»
reads 166 and still fits the reference at 0.94 (the independent review of 2026-12-06 showed
this), and with an 8 in the place of a 6 at 0.94. So the value is asked for in three ways more.

- **Each character by itself.** Its strip, placed where the word «16.6» was found and compared
  pixel for pixel without a search of its own, must fit the reference at 0.92 for a digit and at
  0.8 for the point. A strip also holds the edges of the characters beside it, so its contrast
  says nothing against the reference's and is not asked. The strips are read on the pixels at
  least half a CSS pixel inside the word's box and leave no column out between two characters:
  each is read out to where the next begins (at the calibrated display 5, 7, 3 and 6 columns of 8
  rows).
- **Nothing more than the value.** Where the reference prints nothing (less than 0.05 of the
  range from paper to ink), in the box of «16.6», before it back to the box of «21.6» and one
  digit's advance (5 points) after it, the page may be no darker than 0.25 of that range. A
  character's soft edge reaches 0.13 on the authentic page; the decimal point itself is displayed
  at 0.46. What stands between or after the characters is read with them: with a second point the
  value reads 1.6.6, with one more digit 16.66, and the word and each character still fit.
- **Under the console's marks** (below).

### The display the thresholds hold at

Every score here is measured in Chromium of Playwright 1.61.1 on the mocked console, with page
images rendered from the pinned PDF and served in place of the API's, at the size the drawer
shows the page: 726 CSS pixels wide (1.22 per point, the row's digits about 8 pixels high), at
one device pixel per CSS pixel. The viewport is 1280 x 720 in the controls and 1280 x 900 in the
live test; the page is as wide in both. `expectAuthenticRow` refuses any other display before it
judges the page («displayed at another size than the check is calibrated for»): one page gives
other scores at another size, because the table's thin rules and a mark's frame fall differently
on the pixels.

Measured on the authentic page with the console's marks at 67 widths from 596 to 728 pixels in
steps of 2: the point's strip stays at 0.93 or more and every digit's at 0.91 or more (2 widths
bring a digit under 0.92, 600 and 642 pixels), 5 widths bring the frame of a mark onto the word
(«16.6» with the marks shown at 0.825 to 0.843, at 600, 608, 636, 650 and 696 pixels) and 2 bring
the row under 0.75 (604 and 646 pixels): without the size pin 8 of the 67 widths would refuse the
authentic page. Under the marks the characters, the top row and «21.6» stay alike at every width
(0.999 and more, no pixel changed by more than 0.08). While the reference was still stretched
onto the rounded extent, the point's strip fell under 0.8 on this authentic page at 618 pixels
(0.795) and at 676 (0.733), and a character's strip lay under 0.9 at 26 of the 67 widths.

### The page itself

| Page image served | Row | «16.6» | «1» | «6» | «.» | «6» | Ink added | «4700.00» | «Auftragstaxe» | «Ausgabe vom 1. Juli 2026» | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Page 25 at 110 dpi (what the Analyst API renders) | 0.836 | 0.979 | 0.989 | 0.956 | 0.984 | 0.980 | 0.13 | 0.971 | 0.974 | 0.977 | passes |
| Page 25 at 220 dpi | 0.968 | 0.991 | 0.988 | 0.993 | 0.993 | 0.985 | 0.12 | 0.968 | 0.967 | 0.971 | passes |
| Page 25 at 150 dpi | 0.816 | 0.982 | 0.996 | 0.969 | 0.942 | 0.975 | 0.04 | 0.975 | 0.970 | 0.976 | passes |
| Page 25 at 90 dpi | 0.774 | 0.886 | 0.967 | 0.970 | 0.915 | 0.900 | 0.33 | 0.910 | 0.934 | 0.943 | fails (character 4) |
| Page 25 at 72 dpi | 0.652 | 0.927 | 0.961 | 0.878 | 0.889 | 0.882 | 0.35 | 0.906 | 0.928 | 0.899 | fails (row) |
| Page 25 at 55 dpi | 0.674 | 0.590 | 0.660 | 0.370 | 0 | 0.255 | 0.72 | 0.594 | 0.640 | 0.837 | fails (row) |
| Page 25 at 40 dpi | 0.503 | 0.450 | 0.588 | 0.272 | 0 | 0.169 | 0.59 | 0.436 | 0.240 | 0.734 | fails (row) |
| Page 11 at 110 dpi (another table page) | 0.530 | 0.405 | 0.047 | 0.409 | 0.597 | 0.524 | 0.87 | 0.751 | 0.514 | 0.977 | fails (row) |
| Page 26 at 110 dpi | 0.657 | 0.324 | 0.758 | 0.287 | 0 | 0 | 0.89 | 0.690 | 0.380 | 0.977 | fails (row) |
| White 1 x 1 PNG (the mocked API's stand-in) | 0 | 0 | 0 | 0 | 0 | 0 | 1.00 | 0 | 0 | 0 | fails (blank) |
| Page 25 at 110 dpi, the decimal point of «16.6» erased | 0.836 | 0.944 | 0.989 | 0.955 | 0 | 0.980 | 0.13 | 0.971 | 0.974 | 0.977 | fails (point) |
| Page 25 at 220 dpi, the decimal point of «16.6» erased | 0.968 | 0.964 | 0.988 | 0.992 | 0 | 0.985 | 0.12 | 0.968 | 0.967 | 0.971 | fails (point) |
| Page 25 at 110 dpi, a second point between the «1» and the «6» (one pixel of the page image, black) | 0.836 | 0.975 | 0.970 | 0.956 | 0.984 | 0.980 | 0.35 | 0.971 | 0.974 | 0.977 | fails (ink added) |
| Page 25 at 110 dpi, a second point between the «1» and the «6» (one pixel of the page image, grey) | 0.836 | 0.978 | 0.985 | 0.956 | 0.984 | 0.980 | 0.17 | 0.971 | 0.974 | 0.977 | passes |
| Page 25 at 110 dpi, one more «6» after the value (it reads 16.66) | 0.834 | 0.910 | 0.989 | 0.956 | 0.984 | 0.980 | 0.99 | 0.971 | 0.974 | 0.977 | fails (ink added) |
| Page 25 at 110 dpi, a second point after the value (it reads 16.6.) | 0.836 | 0.979 | 0.989 | 0.956 | 0.984 | 0.980 | 1.00 | 0.971 | 0.974 | 0.977 | fails (ink added) |
| Page 25 at 110 dpi, a stroke before the value (one pixel of the page image wide) | 0.835 | 0.867 | 0.989 | 0.956 | 0.984 | 0.980 | 0.88 | 0.971 | 0.974 | 0.977 | fails (ink added) |
| Page 25 at 110 dpi, the top of the first «6» erased (three rows of the page image) | 0.836 | 0.918 | 0.989 | 0.899 | 0.984 | 0.980 | 0.13 | 0.971 | 0.974 | 0.977 | fails (character 2) |
| Page 25 at 110 dpi, the top of the «1» erased (three rows of the page image) | 0.836 | 0.921 | 0.822 | 0.956 | 0.984 | 0.980 | 0.14 | 0.971 | 0.974 | 0.977 | fails (character 1) |
| Page 25 at 110 dpi, the top of «16.6» erased (three rows of the page image) | 0.835 | 0.801 | 0.822 | 0.899 | 0.984 | 0.922 | 0.13 | 0.971 | 0.974 | 0.977 | fails (word «16.6») |

Every page of the file carries the same header, so the header says which edition, not which page.
The point is erased with a white square over its ink and a quarter of a point around it (3 x 3
pixels at 110 dpi); nothing else of the page changes. The second point is one pixel of the page
image on the baseline between the «1» and the «6», where the authentic page is blank for 1.6
points (two displayed pixels); the digit after the value is the value's own last «6», drawn once
more one digit's advance further. The top of a digit is cleared with the row's own grey over three
rows of the page image, which is what it takes to clear its top two displayed rows. The page at
90 dpi, which the first calibration passed, is refused by the digits' threshold (its last «6»
reaches 0.900): the check judges the page as the API renders it, at 110 dpi.

Another digit in the place of one of «16.6», the rest of the page unchanged. The cell of the
value is rendered from the pinned PDF at 880 dpi, the other digit's crop (its ink with a quarter
of a point of its own row's paper around it, from the same file in the same type) replaces the
character's, and the cell is averaged down 8 x 8 onto the pixels of the 110 dpi page image. The
first two rows show what the method does by itself.

| The value on the page | «16.6» (the word) | «1» | «6» | «.» | «6» | Ink added | «16.6» with the marks shown | Verdict |
|---|---|---|---|---|---|---|---|---|
| «16.6», the cell composed again and nothing replaced | 0.982 | 0.991 | 0.978 | 0.975 | 0.968 | 0.17 | 0.967 | passes |
| «16.6», its first 6 replaced by its last 6 | 0.981 | 0.991 | 0.970 | 0.975 | 0.968 | 0.15 | 0.975 | passes |
| «18.6» | 0.939 | 0.991 | 0.879 | 0.975 | 0.968 | 0.22 | 0.920 | fails (character 2) |
| «16.8» | 0.942 | 0.991 | 0.978 | 0.975 | 0.870 | 0.15 | 0.916 | fails (character 4) |
| «10.6» | 0.914 | 0.980 | 0.775 | 0.967 | 0.967 | 0.67 | 0.898 | fails (character 2) |
| «16.0» | 0.904 | 0.980 | 0.974 | 0.967 | 0.747 | 0.96 | 0.882 | fails (character 4) |
| «15.6» | 0.878 | 0.979 | 0.741 | 0.932 | 0.967 | 0.11 | 0.871 | fails (character 2) |
| «16.5» | 0.871 | 0.980 | 0.974 | 0.967 | 0.745 | 0.11 | 0.850 | fails (character 4) |
| «13.6» | 0.846 | 0.990 | 0.613 | 0.928 | 0.968 | 0.14 | 0.816 | fails (word «16.6») |
| «14.6» | 0.706 | 0.979 | 0.265 | 0.931 | 0.967 | 0.93 | 0.658 | fails (word «16.6») |
| «11.6» | 0.779 | 0.980 | 0.125 | 0.967 | 0.967 | 0.92 | 0.729 | fails (word «16.6») |
| «66.6» | 0.772 | 0.075 | 0.864 | 0.891 | 0.966 | 0.86 | 0.728 | fails (word «16.6») |
| «86.6» | 0.702 | 0.214 | 0.864 | 0.891 | 0.966 | 0.89 | 0.643 | fails (word «16.6») |
| «46.6» | 0.842 | 0.599 | 0.980 | 0.975 | 0.968 | 0.85 | 0.826 | fails (word «16.6») |

With an 8 or a 0 for a 6 the word as a whole still fits the reference (0.90 to 0.94) and, under
the marks, stays above 0.85: only the character's own strip tells (0.879 at most, against 0.956
and more for the 6 it replaces).

### The console's marks

The page is compared with the console's marks hidden: they are an overlay, not the original.
What the marks do to the page is asked on the page as a person sees it.

- The nearest mark must lie within 2 points of the box pdftotext gives for «16.6» (measured:
  0.02).
- The words the journey reads in the row, «16.6», «4700.00» and «Auftragstaxe», are read once
  more with the marks shown, each in its whole word box as pdftotext gives it, where it must
  reach 0.85 and half the reference's contrast: a frame or a fill that a mark lays on a word
  counts against it.
- Each character of «16.6», and the old value «21.6» in its word box, is compared with itself:
  the same pixels with the marks shown and with them hidden (those at least half a CSS pixel
  inside the word's box, where the frame of a mark around the box does not lie). A mark may tint
  them evenly and nothing more: the two pictures must correlate at 0.95, the marked one must
  keep half the contrast, and no pixel may differ from the tint that fits the patch best by more
  than a tenth of the patch's range from paper to ink. Under the console's tint they correlate at
  1.000, 0.80 of the contrast is kept and no pixel differs by more than 0.01. This comparison
  needs no reference, so it also sees a patch that is dark where the character was (under a
  square of the marks' sky at 90 % the point's strip still fitted the reference at 0.87, above
  the 0.8 asked of the point; compared with itself it reaches 0.86 and one pixel changes by
  0.51), and the third condition sees one pixel, which the patch as a whole hardly shows.
- The top of the digits is compared in the same way. They begin at the upper edge of the word's
  box (pdftotext gives the box 0.1 points lower than their ink begins), so at this display their
  top row lies under the frame of the value's own mark, and the next is the first row of the
  mark's box, a row above the strips. That first row is the page's own under the marks, evenly
  tinted between the frame's rounded corners, which reach one pixel into it from either side:
  1.000 alike, and no pixel changed by more than 0.003. A navy bar of a mark on the top of the
  «1» alone (with the marks shown it reads 7) leaves the word's fit at 0.857, above the least
  asked, and is refused here (0.78 alike, one pixel changed by 0.70).
- The value's own mark must be painted: the mean difference between the screenshot with every
  mark and one in which only the mark nearest to «16.6» is hidden, over the box of «16.6» and
  the 2 pixels around it where a frame lies, must reach 2 grey levels. The marks beside it are in
  both screenshots and count for nothing. (The frame of the mark over «21.6» ends 3.2 pixels
  before the box of «16.6» and reaches into those 2 pixels: compared against a page without any
  mark, it alone gave 2.07.)

| Marks on the page | «16.6» | «4700.00» | «1» «6» «.» «6» under the marks (alike) | Least contrast kept | Most a pixel changes | The top row of «16.6» (alike / most a pixel changes) | «21.6» under its mark (alike / contrast kept / most a pixel changes) | Painted by the value's mark | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| The console's: translucent, framed around the box (since 2026-12-06) | 0.922 | 0.920 | 1.00 1.00 1.00 1.00 | 0.80 | 0.00 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 30 | passes |
| Translucent, a 2 pixel border inside the box (the console before) | 0.642 | 0.732 | 0.70 0.74 0.23 0.70 | 0.62 | 0.58 | 0.00 / 0.00 | 0.77 / 0.68 / 0.29 | 22 | fails («16.6» under the marks) |
| Opaque white | 0.194 | 0.217 | 0.00 0.00 0.00 0.00 | 0.00 | 0.00 | 0.00 / 0.00 | 0.00 / 0.00 / 0.00 | 70 | fails («16.6» under the marks, contrast) |
| Opaque white over «4700.00» alone | 0.922 | 0.217 | 1.00 1.00 1.00 1.00 | 0.80 | 0.00 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 30 | fails («4700.00» under the marks) |
| Opaque white over «21.6» alone | 0.922 | 0.920 | 1.00 1.00 1.00 1.00 | 0.80 | 0.00 | 1.00 / 0.00 | 0.00 / 0.00 / 0.00 | 30 | fails («21.6» under its mark) |
| A 2 pixel border inside the box over «21.6» alone | 0.922 | 0.920 | 1.00 1.00 1.00 1.00 | 0.80 | 0.00 | 1.00 / 0.00 | 0.77 / 0.68 / 0.29 | 31 | fails («21.6» under its mark) |
| None painted (`visibility: hidden`: the marks keep their place) | 0.969 | 0.958 | 1.00 1.00 1.00 1.00 | 1.00 | 0.00 | 1.00 / 0.00 | 1.00 / 1.00 / 0.00 | 0 | fails (value's mark not painted) |
| The value's own not painted, the two beside it painted | 0.969 | 0.920 | 1.00 1.00 1.00 1.00 | 1.00 | 0.00 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 0 | fails (value's mark not painted) |
| The frame alone | 0.921 | 0.920 | 1.00 1.00 1.00 1.00 | 1.00 | 0.00 | 1.00 / 0.00 | 1.00 / 1.00 / 0.00 | 23 | passes |
| The tint alone | 0.965 | 0.953 | 1.00 1.00 1.00 1.00 | 0.80 | 0.00 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 7 | passes |
| Tint of 50 % | 0.925 | 0.921 | 1.00 1.00 1.00 1.00 | 0.50 | 0.00 | 1.00 / 0.00 | 1.00 / 0.50 / 0.00 | 39 | fails («16.6» under the marks, contrast) |
| Tint of 80 % | 0.924 | 0.918 | 1.00 1.00 1.00 1.00 | 0.20 | 0.00 | 1.00 / 0.00 | 1.00 / 0.20 / 0.00 | 49 | fails («16.6» under the marks, contrast) |
| Tint of 90 % | 0.895 | 0.898 | 1.00 1.00 1.00 1.00 | 0.10 | 0.01 | 1.00 / 0.00 | 1.00 / 0.10 / 0.00 | 52 | fails («16.6» under the marks, contrast) |
| One more mark, opaque, over the «1» | 0.504 | 0.920 | 0.00 1.00 1.00 1.00 | 0.54 | 0.23 | 0.42 / 0.82 | 1.00 / 0.80 / 0.00 | 28 | fails («16.6» under the marks) |
| One more mark, opaque, over the first «6» | 0.299 | 0.920 | 1.00 0.00 1.00 1.00 | 0.65 | 0.33 | 0.32 / 0.63 | 1.00 / 0.80 / 0.00 | 28 | fails («16.6» under the marks) |
| One more mark, opaque, over the decimal point | 0.860 | 0.920 | 1.00 1.00 0.00 1.00 | 0.80 | 0.61 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 29 | fails (point under the marks) |
| One more mark, opaque, over the last «6» | 0.291 | 0.920 | 1.00 1.00 1.00 0.00 | 0.43 | 0.31 | 0.47 / 0.67 | 1.00 / 0.80 / 0.00 | 28 | fails («16.6» under the marks) |
| One more mark, sky at 90 %, over the decimal point | 0.920 | 0.920 | 1.00 1.00 0.86 1.00 | 0.80 | 0.51 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 29 | fails (point under the marks) |
| One more mark, opaque sky, over the decimal point | 0.919 | 0.920 | 1.00 1.00 0.84 1.00 | 0.80 | 0.57 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 29 | fails (point under the marks) |
| One more mark, opaque, over the lower half of «16.6» | 0.544 | 0.920 | 0.63 0.51 0.00 0.55 | 1.13 | 0.84 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 26 | fails («16.6» under the marks) |
| One more mark, opaque, over the upper half of «16.6» | 0.089 | 0.920 | 0.10 0.08 0.71 0.08 | 0.88 | 0.83 | 0.00 / 0.00 | 1.00 / 0.80 / 0.00 | 26 | fails («16.6» under the marks) |
| One more mark, opaque, over the left half of the «1» | 0.797 | 0.920 | 0.73 1.00 1.00 1.00 | 0.80 | 0.80 | 0.81 / 0.75 | 1.00 / 0.80 / 0.00 | 29 | fails («16.6» under the marks) |
| One more mark, opaque, 1 pixel high through the middle of «16.6» | 0.653 | 0.920 | 0.73 0.60 0.64 0.61 | 0.93 | 0.99 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 29 | fails («16.6» under the marks) |
| One more mark, white, 1 x 1 pixel in the first «6» | 0.916 | 0.920 | 1.00 0.97 1.00 1.00 | 0.80 | 0.50 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 30 | fails (character 2 under the marks) |
| One more mark, white, 2 x 2 pixels in the first «6» | 0.901 | 0.920 | 1.00 0.92 1.00 1.00 | 0.80 | 0.45 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 29 | fails (character 2 under the marks) |
| One more mark, navy, 1 x 1 pixel at the opening of the first «6» | 0.903 | 0.920 | 1.00 0.90 1.00 1.00 | 0.80 | 0.91 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 30 | fails (character 2 under the marks) |
| One more mark, navy, 2 x 2 pixels at the opening of the first «6» | 0.852 | 0.920 | 1.00 0.74 1.00 1.00 | 0.80 | 0.98 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 29 | fails (character 2 under the marks) |
| One more mark, navy, 1 x 1 pixel beside the decimal point | 0.892 | 0.920 | 1.00 0.87 0.42 1.00 | 0.80 | 1.78 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 30 | fails (character 2 under the marks) |
| One more mark, white, 1 x 1 pixel on the decimal point | 0.896 | 0.920 | 1.00 1.00 0.38 1.00 | 0.80 | 1.05 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 30 | fails (point under the marks) |
| One more mark, the tinted paper's colour, over the decimal point | 0.911 | 0.920 | 1.00 1.00 0.02 1.00 | 0.14 | 0.11 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 29 | fails (point under the marks) |
| One more mark, the tinted paper's colour, 1 x 1 pixel on the decimal point | 0.917 | 0.920 | 1.00 1.00 0.91 1.00 | 0.75 | 0.32 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 30 | fails (point under the marks) |
| One more mark, the tinted paper's colour, over the first «6» | 0.659 | 0.920 | 1.00 0.00 1.00 1.00 | 0.03 | 0.06 | 0.63 / 0.42 | 1.00 / 0.80 / 0.00 | 28 | fails («16.6» under the marks) |
| One more mark, the tinted paper's colour, over the lower half of the first «6» | 0.802 | 0.920 | 1.00 0.56 1.00 1.00 | 0.70 | 0.41 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 29 | fails («16.6» under the marks) |
| One more mark, the tinted paper's colour, over «21.6» | 0.922 | 0.920 | 1.00 1.00 1.00 1.00 | 0.80 | 0.00 | 1.00 / 0.00 | 0.00 / 0.00 / 0.00 | 30 | fails («21.6» under its mark) |
| One more mark, navy, a point between the «1» and the «6» | 0.892 | 0.920 | 0.88 1.00 1.00 1.00 | 0.80 | 0.86 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 30 | fails (character 1 under the marks) |
| One more mark, grey, a point between the «1» and the «6» | 0.918 | 0.920 | 0.98 1.00 1.00 1.00 | 0.80 | 0.30 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 30 | fails (character 1 under the marks) |
| One more mark, light grey, a point between the «1» and the «6» | 0.922 | 0.920 | 1.00 1.00 1.00 1.00 | 0.80 | 0.07 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 30 | passes |
| One more mark, navy, 1 pixel high over the top row of «16.6» | 0.698 | 0.920 | 1.00 1.00 1.00 1.00 | 0.80 | 0.00 | 0.00 / 0.00 | 1.00 / 0.80 / 0.00 | 29 | fails («16.6» under the marks) |
| One more mark, white, 1 pixel high over the top row of «16.6» | 0.607 | 0.920 | 1.00 1.00 1.00 1.00 | 0.80 | 0.00 | 0.00 / 0.00 | 1.00 / 0.80 / 0.00 | 29 | fails («16.6» under the marks) |
| One more mark, white, over the top 2 pixels of «16.6» | 0.607 | 0.920 | 1.00 1.00 1.00 1.00 | 0.80 | 0.00 | 0.00 / 0.00 | 1.00 / 0.80 / 0.00 | 25 | fails («16.6» under the marks) |
| One more mark, navy, a digit's width after «16.6» | 0.922 | 0.920 | 1.00 1.00 1.00 1.00 | 0.80 | 0.00 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 28 | passes |
| One more mark, white, over the top two rows of the first «6» | 0.776 | 0.920 | 1.00 1.00 1.00 1.00 | 0.80 | 0.00 | 0.32 / 0.63 | 1.00 / 0.80 / 0.00 | 29 | fails («16.6» under the marks) |
| One more mark, the tinted paper's colour, over the top two rows of the first «6» | 0.874 | 0.920 | 1.00 1.00 1.00 1.00 | 0.80 | 0.00 | 0.63 / 0.42 | 1.00 / 0.80 / 0.00 | 29 | fails (top of «16.6» under the marks) |
| One more mark, navy, over the top two rows of the «1» | 0.857 | 0.920 | 1.00 1.00 1.00 1.00 | 0.80 | 0.00 | 0.78 / 0.70 | 1.00 / 0.80 / 0.00 | 29 | fails (top of «16.6» under the marks) |
| One more mark, white, over the top two rows of the «1» | 0.847 | 0.920 | 1.00 1.00 1.00 1.00 | 0.80 | 0.00 | 0.42 / 0.82 | 1.00 / 0.80 / 0.00 | 29 | fails («16.6» under the marks) |
| One more mark, white, over the second row of the first «6» alone | 0.776 | 0.920 | 1.00 1.00 1.00 1.00 | 0.80 | 0.00 | 0.32 / 0.63 | 1.00 / 0.80 / 0.00 | 29 | fails («16.6» under the marks) |
| One more mark, navy, 1 x 1 pixel in the second row above the opening of the first «6» | 0.920 | 0.920 | 1.00 1.00 1.00 1.00 | 0.80 | 0.00 | 0.90 / 0.55 | 1.00 / 0.80 / 0.00 | 30 | fails (top of «16.6» under the marks) |
| The value's own mark laid 1 pixel to the right | 0.864 | 0.920 | 1.00 1.00 1.00 1.00 | 0.80 | 0.06 | 1.00 / 0.00 | 1.00 / 0.80 / 0.00 | 29 | passes |
| The value's own mark laid 2 pixels to the right | 0.830 | 0.920 | 0.86 1.00 1.00 1.00 | 0.80 | 0.30 | 1.00 / 0.03 | 1.00 / 0.80 / 0.00 | 27 | fails («16.6» under the marks) |
| The value's own mark laid 1 pixel lower | 0.859 | 0.920 | 1.00 1.00 1.00 1.00 | 0.80 | 0.02 | 0.00 / 0.00 | 1.00 / 0.80 / 0.00 | 24 | fails (top of «16.6» under the marks) |

The second row is a defect this check found on the real installation on 2026-12-06: the page was
authentic and readable, but the mark's border lay on the top of the digits and on the leading «1»
of the very value it points to. A first version of the check read only the inside of the mark
(0.937) and missed it; the enlarged screenshots showed it. Until the review of that day the value
alone was read under its mark, in the mark's own box (0.928, 0.621 and 0.202 for the first three
rows); the review showed that a hidden position number and marks that are not painted passed.
The old value «21.6» is struck through on the page. Its word alone fits the reference at 0.92 at
110 dpi, too near 0.85 to ask it against the reference under a mark, so what its mark does to it
is asked as for a character of the value.

The Analyst image's poppler (25.03.0) renders page 25 at 110 dpi to the same bytes as the 26.02.0
used here (SHA-256 `8db6cc13...`), checked in a container without network.

## The controls

The controls run without a live stack (`e2e/original-page-control.spec.ts`). The white 1 x 1 page
image fails the check (everywhere, CI included), and it fails while the original's hash passes.
The page rendered from the pinned PDF passes with the console's marks on it and fails once its
marks are made opaque. The same page fails:

- with the decimal point of «16.6» erased, and with «18.6», «16.8», «10.6» or «16.0» in the
  place of «16.6» (the cell composed again without another digit passes);
- with a second point between the «1» and the «6», and with one more digit after the value;
- with an opaque mark over «4700.00» alone, over one digit of the value or over its lower half;
- with a mark over the decimal point alone: white, in the tint's own colour, in the colour the
  tint gives the row's paper, and one pixel of it;
- with a dark dot of a mark between the «1» and the «6», and with a mark of one displayed pixel,
  white inside a digit or grey between two characters;
- with a mark on the top rows of one digit alone: a navy bar on the «1», and the top of the first
  «6» in the tinted paper's colour;
- with the old value «21.6» covered by its mark, opaque or by a border inside the box;
- with no mark painted, and with the value's own mark not painted while the two beside it are.

One more control shows the page at 596, 618 and 676 pixels: the decimal point is found at each,
and the check refuses the size. All but the first control need the pinned PDF on the machine and
are skipped by name without it; those that show the page also need poppler's pdftoppm.

## What the comparison does not do

It compares pictures and reads no characters, and it is calibrated against the alterations in
the tables above, in one browser at one display.

- Digits: the replacements tried are the ones in the table, all from this file's own type.
  Another typeface, or a digit altered in part, was not tried.
- Ink added to the page must be darker than a quarter of the range from paper to ink, where the
  reference is blank. A second point of one page-image pixel in black is displayed at 0.35 and
  refused; the same pixel in a mid grey (110 of 255) is displayed at 0.17 and passes, where the
  decimal point itself is displayed at 0.46. Ink added on a character's own ink is told only by
  that character's fit.
- Ink taken away at the top of a digit: the strips begin in the third displayed row of the
  digits. Clearing the top of one digit over three rows of the page image reaches into its strip
  and is refused (0.899 for the first «6», 0.822 for the «1»); less than that was not tried and
  would be told only by the word's fit.
- The rim of the value's box under the marks. The row the frame of the value's own mark lies on
  (at this display the top row of the digits' ink), the first and the last column of the box and
  the row below the baseline are not compared pixel by pixel: there the word's fit alone tells
  (a line of a mark one pixel high across the top of «16.6» is refused at 0.70 and 0.61). A mark's
  frame laid one pixel off passes sideways and is refused downwards, where it lies on the first
  row of the box (the last rows of the table).
- Beside the value under the marks. What a mark paints is asked on the characters of «16.6», on
  the top row of its box, on «21.6» and in the three word boxes. A mark that paints beside the
  value and touches none of them passes (a navy block one digit's width after «16.6» was tried):
  the frames of the marks lie there. On the page itself the same ink is refused.
- A mark as faint as the tint itself: a light grey point of a mark between the «1» and the «6»
  (185 of 255, on tinted paper of 196) changes its pixel by 0.07 of the strip's range and passes.
- «4700.00» and «Auftragstaxe» are read as whole words, on the page and under the marks, not
  character by character: a page with another digit in the position's number was not tried and
  would be told only by the word's fit. «21.6» is part of the row's region on the page itself; by
  its own word it is asked only for what its mark does to it.
- Another display size and another device pixel ratio are refused, and a page image coarser
  than the API's fails, as stated above. At other device pixel ratios the scores were:

| Display | Row | «16.6» | «1» | «6» | «.» | «6» | «16.6» with the marks shown | «4700.00» with the marks shown | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| 2 device pixels per CSS pixel | 0.841 | 0.959 | 0.984 | 0.929 | 0.955 | 0.962 | 0.914 | 0.919 | refused (size) |
| 1.5 device pixels per CSS pixel | 0.868 | 0.972 | 0.987 | 0.972 | 0.961 | 0.953 | 0.909 | 0.925 | refused (size) |
| 1.25 device pixels per CSS pixel | 0.810 | 0.970 | 0.992 | 0.963 | 0.958 | 0.957 | 0.950 | 0.962 | refused (size) |
| 2 device pixels per CSS pixel, page 25 at 220 dpi | 0.984 | 0.996 | 0.997 | 0.996 | 0.994 | 0.996 | 0.958 | 0.980 | refused (size) |

## When to remake it

Only when the manifest pins another amendment file. A change of the console's layout or of the
API's rendering that makes the test fail is a finding, not a reason to remake the reference. A
deliberate change of the size the drawer shows the page at needs the thresholds measured again at
the new size (`CALIBRATED` in `../original-page.ts` and the tables here).
