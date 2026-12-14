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

SNAIL_SVG = """<svg class="seal" viewBox="0 0 100 100" aria-hidden="true"><rect x="6" y="6" width="88" height="88" rx="10" fill="var(--seal)"/><rect x="14" y="14" width="72" height="72" rx="6" fill="none" stroke="var(--paper)" stroke-width="3"/><text x="50" y="70" text-anchor="middle" font-family="Shippori Mincho, Yu Mincho, Hiragino Mincho ProN, serif" font-weight="600" font-size="56" fill="var(--paper)">蝸</text></svg>"""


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
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho:wght@400;600&display=swap">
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
