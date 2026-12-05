# Leon S. Katarzynski - personal website

Plain static site (HTML + one CSS file), black on white, built to be hosted on GitHub Pages.
Structure follows sarahcsteele.com: Home, Research, CV, About Me, Contact.

## Files
- `index.html` - home: the stick figure; the board is the menu (figure drawn by `tools/make_figure.py`, between the FIGURE markers).
- `research.html`, `cv.html`, `about.html`, `contact.html` - pages with placeholders in [square brackets].
- `css/style.css` - all styling.
- `img/hand/*.svg` - Leon's handwriting (menu words), traced from his drawing with `tools/trace_handwriting.py`.
- `fonts/hand.ttf` - handwriting font for the name and section headings. PLACEHOLDER: Reenie Beanie (SIL Open Font License,
  `fonts/OFL-ReenieBeanie.txt`) until a font made from Leon's own handwriting replaces this file (same name, nothing else changes).

## Editing
- Replace the [placeholders] directly in the HTML files.
- CV: save the PDF as `cv.pdf` next to `cv.html` and follow the note in the placeholder box.
- Redraw the homepage figure after changing it: `python3 tools/make_figure.py`.
- Re-trace handwriting: `python3 tools/trace_handwriting.py <image> <x0> <y0> <x1> <y1> <name1> <name2> ...`

## Publishing (GitHub Pages)
1. Create a GitHub repository (or `<username>.github.io` for the short address) and push this folder.
2. Settings -> Pages -> Deploy from branch `main`, folder `/ (root)`.
3. The site appears at `https://<username>.github.io/` (or `/<repo>/`). Point the poster QR code there.
