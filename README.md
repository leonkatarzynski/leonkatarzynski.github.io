# Leon S. Katarzynski - personal website

Plain static site (HTML + one CSS file), black on white, built to be hosted on GitHub Pages.
Structure follows sarahcsteele.com: Home, Research, CV, Contact (About Me removed 2026-12-07; its handwriting stays in `img/hand/about.svg`).

## Files
- `index.html` - home: the stick figure; the board is the menu (figure drawn by `tools/make_figure.py`, between the FIGURE markers).
- `research.html` (AGU26 poster, abstract), `cv.html` (embedded CV), `contact.html` - the pages.
- `files/` - the PDFs (poster, CV); `img/agu26_poster.jpg` - poster preview (sips render of the PDF, 1600 px).
- `css/style.css` - all styling.
- `img/hand/*.svg` - Leon's handwriting (name and menu words), traced as filled outlines with `tools/trace_handwriting.py`. (`tools/trace_centerline.py` drew an earlier, centre-line version of the name; no longer used.)
- `fonts/hand.ttf` - the earlier placeholder handwriting font (Reenie Beanie, OFL); no longer used since the name was traced (2026-12-08).

## Editing
- Replace the [placeholders] directly in the HTML files.
- New CV: replace `files/Katarzynski_CV.pdf` and update the "Current as of" line in `cv.html`.
- Redraw the homepage figure after changing it: `python3 tools/make_figure.py`.
- Re-trace handwriting: `python3 tools/trace_handwriting.py <image> <x0> <y0> <x1> <y1> <name1> <name2> ...`
  (optional `TRACE_LEVEL=0.52` for thinner strokes)
- Re-trace the name: `python3 tools/trace_handwriting.py 7.jpg 380 118 610 172 name` (the upper-right name of Leon's 740 px drawing of 2026-12-08, default TRACE_LEVEL; writes `img/hand/name.svg`)

## Publishing (GitHub Pages)
1. Create a GitHub repository (or `<username>.github.io` for the short address) and push this folder.
2. Settings -> Pages -> Deploy from branch `main`, folder `/ (root)`.
3. The site appears at `https://<username>.github.io/` (or `/<repo>/`). Point the poster QR code there.
