"""snailku site tool. Needs only Python 3.10+ (no packages).

  python snail.py new        write a new poem, preview it, publish it
  python snail.py publish    commit + push any changed poems/pages
  python snail.py serve      build and preview at http://localhost:8000
  python snail.py build      build the site into _site/
"""
from __future__ import annotations

import datetime as dt
import html
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass
from email.utils import format_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
POEMS = ROOT / "poems"
OUT = ROOT / "_site"
SITE_URL = "https://snailku.com"
SITE_NAME = "snailku"
TAGLINE = "haikus for gastropals"

SNAIL_SVG = """<svg class="seal" viewBox="0 0 100 100" aria-hidden="true"><rect x="6" y="6" width="88" height="88" rx="10" fill="var(--seal)"/><rect x="14" y="14" width="72" height="72" rx="6" fill="none" stroke="var(--paper)" stroke-width="3"/><path fill="var(--paper)" d="M65.7 24.7Q65.8 24.4 66.1 23.9Q66.4 23.5 66.6 23.2Q66.8 23 67 23Q67.4 23 68.7 24Q70.1 24.9 71.3 26Q72.4 27 72.4 27.4Q71.8 28.3 69.9 28.5V45.1H70.6L71.3 43.9Q71.4 43.7 71.6 43.4Q71.8 43 72 42.9Q72.2 42.7 72.4 42.7Q73 42.7 74.6 44.5Q76.3 46.3 76.3 46.9Q76 47.3 75.5 47.6Q74.9 47.9 74.2 48V71.3Q74.2 74.1 72.9 75.4Q71.6 76.7 67.8 76.9Q67.8 75.1 66.7 73.9Q65.6 72.7 62.3 72.2V71.5Q66.4 71.7 68.5 71.7Q69.1 71.7 69.3 71.5Q69.6 71.3 69.6 70.9V46.8H49.7V61.4Q49.8 68.6 50.2 75.1Q49.8 75.8 48.5 76.4Q47.3 77 45.9 77Q45.3 77 44.9 76.7Q44.5 76.3 44.5 75.8Q44.8 72.4 44.9 69.2Q45.1 65.9 45.2 60.7V42.9L49.1 44.7V35.8Q49.1 28.5 48.4 23.9L54.1 26.3H64.7ZM27.5 72.6Q27.2 73.7 26.2 74L23.7 68Q26.3 67.7 32.1 66.5V54.6H30.1V56.8Q30.1 57.2 29 57.7Q27.9 58.2 26.8 58.2Q26.3 58.2 26.1 57.9Q25.8 57.5 25.8 57.1Q26 54.2 26.2 49.2V44.6Q26.2 37.3 25.4 32.7L30.4 34.9H32.1Q32.1 27.7 31.4 23.1Q35 24.1 36.4 24.7Q37.8 25.2 37.8 25.6Q37.8 25.9 37.4 26.1L36.4 26.7V34.9H38.3L39.3 33.7Q39.4 33.5 39.8 33Q40.3 32.6 40.7 32.6Q41 32.6 42.1 33.3Q43.1 34 44 34.8Q44.9 35.6 44.9 36Q44.4 36.7 42.9 37V43.3Q43.1 51.2 43.3 55.5Q43 56 41.8 56.6Q40.6 57.1 39.6 57.1H38.9V54.6H36.4V65.6L39.7 64.8Q39.3 62.3 38.3 58.9L39 58.7Q41.9 61 43.2 63.5Q44.5 66 44.5 68.2Q44.5 69.9 43.9 70.9Q43.2 71.9 42.1 71.9Q41.1 71.9 40.2 70.8Q40.3 70.5 40.3 69.7Q40.3 68.2 40 66.3Q34.1 69.5 27.5 72.6ZM65.3 28H53.6V45.1H57.7V43.9Q57.7 36.5 57 31.9L61.9 34.1H65.3ZM65.3 35.7H61.5V45.1H65.3ZM32.6 36.5H30.1V52.9H32.6ZM36 36.5V52.9H38.9V36.5ZM62.5 50.8Q62.6 50.6 62.8 50.3Q63.1 50 63.3 49.8Q63.5 49.6 63.7 49.6Q64.3 49.6 65.9 51Q67.5 52.5 67.5 53.1Q67.1 53.7 65.8 54V58.3Q66 63.5 66.2 66.6Q65.9 67 64.7 67.5Q63.6 68 62.6 68Q62.2 68 62 67.7Q61.8 67.3 61.8 66.9Q61.9 66.7 62.1 66V64.9H57.2V66Q57.2 66.6 57.3 67Q57.3 67.5 57.3 67.7Q57.2 68.2 56.1 68.7Q55 69.3 53.8 69.3Q53.5 69.3 53.2 68.9Q53 68.6 53 68.1Q53.2 66 53.3 62.9V59.7Q53.3 53.6 52.7 49.9L57.5 52H61.6ZM57.2 53.6V63.3H62.1V53.6Z"/></svg>"""


# ---------------------------------------------------------------- content

@dataclass
class Poem:
    slug: str
    date: dt.date
    lines: list[str]
    number: int | None = None
    title: str | None = None
    author: str | None = None
    lost: bool = False

    @property
    def url(self) -> str:
        return f"/{self.slug}/"

    @property
    def label(self) -> str:
        return f"No. {self.number}" if self.number else (self.title or self.slug)

    @property
    def first_line(self) -> str:
        return self.lines[0] if self.lines else ""


def read_poem(path: Path) -> Poem:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    if not text.startswith("---\n"):
        raise ValueError(f"{path.name}: must start with a '---' header block")
    _, header, body = text.split("---\n", 2)
    meta = {}
    for raw in header.splitlines():
        if raw.strip():
            key, _, value = raw.partition(":")
            meta[key.strip()] = value.strip()
    if "date" not in meta:
        raise ValueError(f"{path.name}: missing 'date: YYYY-MM-DD'")
    lines = [l.rstrip() for l in body.strip().splitlines()]
    poem = Poem(
        slug=path.stem,
        date=dt.date.fromisoformat(meta["date"]),
        lines=lines,
        number=int(meta["number"]) if meta.get("number") else None,
        title=meta.get("title"),
        author=meta.get("author"),
        lost=meta.get("lost", "").lower() == "true",
    )
    if not poem.lines and not poem.lost:
        raise ValueError(f"{path.name}: the poem has no lines")
    return poem


def load_poems() -> list[Poem]:
    poems = [read_poem(p) for p in POEMS.glob("*.md")]
    poems.sort(key=lambda p: (p.date, p.number or 0))
    return poems


# ---------------------------------------------------------------- templates

e = html.escape


def page(title: str, body: str, *, path: str, current: str = "", description: str = TAGLINE) -> str:
    def nav(href: str, text: str) -> str:
        cur = ' aria-current="page"' if current == href else ""
        return f'<a href="{href}"{cur}>{text}</a>'

    full_title = f"{title} · {SITE_NAME}" if title else f"{SITE_NAME} · {TAGLINE}"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(full_title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{SITE_URL}{path}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="alternate" type="application/rss+xml" title="{SITE_NAME}" href="/feed.xml">
<link rel="preload" href="/fonts/ShipporiMincho-400.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/style.css">
<meta property="og:title" content="{e(full_title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{SITE_URL}{path}">
</head>
<body>
<header class="site-header"><div class="wrap">
<a class="brand" href="/">{SNAIL_SVG}<span><b>{SITE_NAME}</b><small>{TAGLINE}</small></span></a>
<nav>{nav("/archive/", "archive")}{nav("/about/", "about")}<a href="/random/">random</a></nav>
</div></header>
<main><div class="wrap">
{body}
</div></main>
<footer><div class="wrap"><span>snail time is slow time</span><a href="/feed.xml">rss</a></div></footer>
</body>
</html>
"""


def poem_figure(p: Poem, cls: str = "poem--hero") -> str:
    if p.lost:
        verse = '<p class="lost">This snailku slipped away when the old site moved. It may yet crawl back.</p>'
    else:
        verse = "<p>" + "\n".join(e(l) for l in p.lines) + "</p>"
    by = f" · {e(p.author)}" if p.author else ""
    when = p.date.strftime("%B %-d, %Y") if sys.platform != "win32" else p.date.strftime("%B %#d, %Y")
    return (
        f'<figure class="poem {cls}">{verse}'
        f'<figcaption><span class="no">{e(p.label)}</span>{by} · <time datetime="{p.date}">{when}</time></figcaption>'
        f"</figure>"
    )


def pager(prev: Poem | None, nxt: Poem | None) -> str:
    left = f'<a href="{prev.url}" rel="prev">← {e(prev.label)}</a>' if prev else "<span></span>"
    right = f'<a href="{nxt.url}" rel="next">{e(nxt.label)} →</a>' if nxt else "<span></span>"
    return f'<div class="pager">{left}{right}</div>'


def redirect_page(target: str) -> str:
    return f"""<!doctype html><meta charset="utf-8"><title>Moved</title>
<link rel="canonical" href="{SITE_URL}{target}"><meta http-equiv="refresh" content="0; url={target}">
<p>This snail has moved to <a href="{target}">{target}</a>.</p>
"""


def write(rel: str, content: str) -> None:
    dest = OUT / rel.lstrip("/")
    if rel.endswith("/"):
        dest = dest / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(content, encoding="utf-8")


# ---------------------------------------------------------------- build

def build() -> list[Poem]:
    poems = load_poems()
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "static", OUT)

    slugs = [p.slug for p in poems]
    if len(set(slugs)) != len(slugs):
        raise ValueError("two poems share a file name")

    # one page per poem
    for i, p in enumerate(poems):
        prev = poems[i - 1] if i > 0 else None
        nxt = poems[i + 1] if i + 1 < len(poems) else None
        desc = " / ".join(p.lines) if p.lines else TAGLINE
        write(p.url, page(p.label, poem_figure(p) + pager(prev, nxt), path=p.url, description=desc))

    # home: the latest poem
    latest = poems[-1]
    home = poem_figure(latest) + pager(poems[-2] if len(poems) > 1 else None, None)
    write("/", page("", home, path="/", current="/", description=" / ".join(latest.lines)))

    # archive, newest first, grouped by year
    parts = ["<h1>Archive</h1>"]
    year = None
    for p in reversed(poems):
        if p.date.year != year:
            if year is not None:
                parts.append("</ul>")
            year = p.date.year
            parts.append(f'<h2>{year}</h2><ul class="archive">')
        num = p.number if p.number else "guest"
        line = "<em>lost</em>" if p.lost else e(p.first_line)
        parts.append(f'<li><span class="num">{num}</span><a href="{p.url}">{line}</a></li>')
    parts.append("</ul>")
    parts.append('<p class="note">Snailku 1–190 are offline.</p>')
    write("/archive/", page("Archive", "\n".join(parts), path="/archive/", current="/archive/"))

    # about
    about = "<h1>Snailku, a primer</h1>\n" + (ROOT / "pages" / "about.html").read_text(encoding="utf-8")
    write("/about/", page("About", about, path="/about/", current="/about/"))

    # random: tiny client-side hop to any poem
    urls = json.dumps([p.url for p in poems if not p.lost])
    write("/random/", page("Random", f'<p>Finding a snail…</p><script>var u={urls};location.replace(u[Math.floor(Math.random()*u.length)])</script><noscript><a href="/archive/">archive</a></noscript>', path="/random/"))

    # 404
    (OUT / "404.html").write_text(
        page("Not found", '<h1>No snail here</h1><p>It may have wandered off. Try the <a href="/archive/">archive</a>.</p>', path="/404.html"),
        encoding="utf-8",
    )

    # redirects from the old WordPress URLs
    redirects = ROOT / "redirects.txt"
    if redirects.exists():
        for raw in redirects.read_text(encoding="utf-8").splitlines():
            if raw.strip() and not raw.startswith("#"):
                old, new = raw.split()
                write(old, redirect_page(new))

    # RSS feed + sitemap
    items = []
    for p in reversed([p for p in poems if not p.lost][-30:]):
        when = dt.datetime.combine(p.date, dt.time(12), dt.timezone.utc)
        verse = "<br>".join(e(l) for l in p.lines)
        items.append(
            f"<item><title>{e(p.label)}</title><link>{SITE_URL}{p.url}</link>"
            f'<guid isPermaLink="true">{SITE_URL}{p.url}</guid><pubDate>{format_datetime(when)}</pubDate>'
            f"<description>{e(verse)}</description></item>"
        )
    (OUT / "feed.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{SITE_NAME}</title>'
        f"<link>{SITE_URL}/</link><description>{TAGLINE}</description><language>en-us</language>"
        + "".join(items) + "</channel></rss>\n",
        encoding="utf-8",
    )
    urls = ["/", "/archive/", "/about/"] + [p.url for p in poems]
    (OUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(f"<url><loc>{SITE_URL}{u}</loc></url>" for u in urls) + "</urlset>\n",
        encoding="utf-8",
    )
    print(f"Built {len(poems)} poems into {OUT.relative_to(ROOT)}/")
    return poems


# ---------------------------------------------------------------- commands

def serve(port: int = 8000) -> None:
    import functools
    import http.server

    build()
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(OUT))
    print(f"Preview at http://localhost:{port}  (Ctrl+C to stop)")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), handler).serve_forever()


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def publish(message: str | None = None) -> None:
    build()  # refuse to publish something that doesn't build
    git("add", "poems", "pages", "static", "redirects.txt")
    if not git("diff", "--cached", "--name-only").strip():
        print("Nothing new to publish.")
        return
    git("commit", "-m", message or "Update snailku")
    print("Pushing to GitHub…")
    subprocess.run(["git", "push"], cwd=ROOT, check=True)
    print("Done. The site updates in a minute or two.")


def new() -> None:
    poems = load_poems()
    number = max(p.number or 0 for p in poems) + 1
    print(f"\nSnailku No. {number}")
    print("Type the poem, one line per line. Press Enter on an empty line when done.\n")
    lines = []
    while True:
        line = input("  > ").rstrip()
        if not line:
            if lines:
                break
            continue
        lines.append(line)

    today = dt.date.today().isoformat()
    when = input(f"\nDate [{today}]: ").strip() or today
    dt.date.fromisoformat(when)  # validate

    path = POEMS / f"{number}.md"
    path.write_text(f"---\nnumber: {number}\ndate: {when}\n---\n" + "\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nSaved {path.relative_to(ROOT)}:\n")
    print("    " + "\n    ".join(lines))

    answer = input("\nPublish to snailku.com now? [Y/n/e=edit file first] ").strip().lower()
    if answer == "e":
        subprocess.run(["notepad" if sys.platform == "win32" else "nano", str(path)])
        answer = input("Publish now? [Y/n] ").strip().lower()
    if answer in ("", "y", "yes"):
        publish(f"Snailku {number}")
    else:
        print(f"Kept locally. Run 'python snail.py publish' when ready.")


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    if cmd == "build":
        build()
    elif cmd == "serve":
        serve(int(sys.argv[2]) if len(sys.argv) > 2 else 8000)
    elif cmd == "new":
        new()
    elif cmd == "publish":
        publish(" ".join(sys.argv[2:]) or None)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
