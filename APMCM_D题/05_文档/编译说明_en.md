# 2026 APMCM Problem D — English edition (LaTeX source)

Team D, registration number TEAM-ID.

## Build

    xelatex main.tex
    xelatex main.tex      # second pass: contents, cross-references, "Page x of N"
    xelatex main.tex      # third pass: settles the total page count in the header

The document needs XeLaTeX (not pdfLaTeX): the official class `apmcmthesis.cls`
loads `ctex` under XeTeX and sets Times New Roman as the main font. No bibtex or
biber run is required; the reference list is a `thebibliography` environment in
`refs_bibitems.tex`, numbered by order of first citation.

## Files

| File | Role |
| --- | --- |
| `main.tex` | master: class options, layout, macros, title page, contents, `\input` order |
| `abstract.tex` | abstract body (page 1) |
| `sec01_restatement.tex` … `sec09_conclusion.tex` | body, one file per section |
| `refs_bibitems.tex` | 17 references, in order of first citation |
| `appx.tex` | Appendices A–F |
| `figures/` | 14 figures, named `figNN_*` by figure number |
| `code_en/` | the modules reproduced in Appendix F (also the source of the line counts in Table A.7) |
| `apmcmthesis.cls`, `apmcmthesis.cfg` | official 2026 class, unmodified except that the section-number format in `\titleformat` is taken from `\thesection` |

## Layout decisions that are easy to undo by accident

- `\renewcommand{\baselinestretch}{1.035}` — the class ships 1.38, a CJK-calibrated
  value that costs about eight pages in English. 1.035 is what makes the body fit
  the 25-page limit; raising it pushes the paper over.
- `\titleformat{\section}` is redefined once in the preamble because the class
  hardcodes `\Roman{section}` into the heading while `\thesection` (and therefore
  the contents list) is arabic.
- The two page styles `mainmatterstyle` / `appendixstyle` print the team number on
  the left and `Page x of N` (or `Appendix`) on the right. `N` is
  `\pageref{LastBodyPage}`, i.e. it counts the body only.
- The abstract environment of the class issues `\newpage`, so the title has to sit
  inside it; anything placed before it lands on a page of its own.

## Content

Half-width punctuation is ASCII throughout, the body is English only, and no
personal or institutional information appears on the summary sheet or in the
headers. Numbers are traceable to the support-package items S1–S14 listed in
Table A.2.
