# snailku

*haikus for gastropals*. The source for [snailku.com](https://snailku.com): a static site
built by one dependency-free Python script and hosted free on GitHub Pages.

## Publish a new poem

**From this computer:** double-click `new-poem.bat` (or run `python snail.py new`).
Type the lines and press Enter on an empty line. It picks the next number, saves
`poems/<number>.md`, then commits and pushes. The site updates a minute or two later.

**From anywhere (phone, other computer):** on GitHub, open the `poems/` folder,
choose **Add file → Create new file**, name it `266.md` (the next number) and write:

```
---
number: 266
date: 2026-12-14
---
First line
Second line
Third line
```

Commit it, and the site rebuilds by itself.

## Other commands

| | |
|---|---|
| `python snail.py serve` | preview at http://localhost:8000 |
| `python snail.py publish` | commit and push any edits you made by hand to poems/pages |
| `python snail.py build` | just build into `_site/` |

## Layout

- `poems/`: one file per poem. Optional header fields: `author:` (guest poems),
  `title:` (poems without a number), `lost: true` (poem text missing).
- `pages/about.html`: the About / primer / contact / links page.
- `static/`: CSS, favicon, `CNAME`. Copied into the site as-is.
- `redirects.txt`: old WordPress URLs mapped to their new paths.
- `tools/import_wordpress.py`: one-off importer used to migrate from WordPress.
- `.github/workflows/deploy.yml`: builds and deploys to GitHub Pages on every push to `main`.
