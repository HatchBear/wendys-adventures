"""Check every link on the built site (docs/).

  python scripts/check_links.py            # internal + external links
  python scripts/check_links.py --live     # also fetch every page from the live GitHub Pages URL

Internal links must resolve to a file in docs/. External links must return HTTP 2xx/3xx.
Sites that refuse automated requests (401/403/429/999) are listed separately so they
can be opened by hand; they are not counted as broken.
"""
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests

from common import ROOT, load_config

DOCS = ROOT / "docs"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept": "text/html,application/xhtml+xml,*/*;q=0.8", "Accept-Language": "en-US,en;q=0.9"}
BOT_BLOCK = {401, 403, 405, 406, 429, 999}


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for k in ("href", "src"):
            if a.get(k) and not a[k].startswith(("data:", "mailto:", "tel:", "#")):
                self.links.append(a[k])


def page_url(base, path):
    rel = path.relative_to(DOCS).as_posix()
    rel = rel[:-len("index.html")] if rel.endswith("index.html") else rel
    return urljoin(base, rel)


def check_external(url, tries=2):
    for attempt in range(tries):
        result = _fetch(url)
        if isinstance(result[1], int) and (result[1] < 400 or result[1] in BOT_BLOCK or result[1] == 404):
            return result
    return result  # still failing after a retry: a real problem, not a slow server


def _fetch(url):
    try:
        r = requests.get(url, headers=UA, timeout=25, allow_redirects=True, stream=True)
        code = r.status_code
        r.close()
        return url, code, r.url
    except requests.RequestException as e:
        return url, f"error: {type(e).__name__}", ""


def main(live=False):
    cfg = load_config()
    base = cfg["site"]["base_url"]
    base_path = urlparse(base).path
    pages = sorted(DOCS.rglob("*.html"))
    internal_bad, external = [], {}
    for p in pages:
        parser = Links()
        parser.feed(p.read_text())
        for href in parser.links:
            full = urljoin(page_url(base, p), href)
            if full.startswith(base):
                rel = full[len(base):].split("#")[0]
                target = DOCS / rel
                if rel == "" or rel.endswith("/"):
                    target = target / "index.html"
                if not target.exists():
                    internal_bad.append((p.relative_to(DOCS), href))
            else:
                external.setdefault(full, set()).add(str(p.relative_to(DOCS)))
    print(f"{len(pages)} pages, {len(external)} unique external links")
    for page, href in internal_bad:
        print(f"  BROKEN internal: {page} -> {href}")

    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(check_external, sorted(external)))
    broken = [r for r in results if not (isinstance(r[1], int) and r[1] < 400) and r[1] not in BOT_BLOCK]
    blocked = [r for r in results if r[1] in BOT_BLOCK]
    for url, code, final in results:
        tag = "ok " if isinstance(code, int) and code < 400 else ("BLOCKED" if code in BOT_BLOCK else "BROKEN")
        moved = final and final.rstrip("/") != url.rstrip("/")
        print(f"  {tag} {code} {url}" + (f"  -> {final}" if moved else ""))

    live_bad = []
    if live:
        for p in pages:
            u = page_url(base, p)
            if p.name == "404.html":
                continue
            r = requests.get(u, headers=UA, timeout=25)
            ok = r.status_code == 200 and "noindex" in r.text
            if not ok:
                live_bad.append((u, r.status_code))
            print(f"  live {'ok ' if ok else 'BAD'} {r.status_code} {u}")

    print(f"\ninternal broken: {len(internal_bad)}  external broken: {len(broken)}  "
          f"blocked-for-scripts (check by hand): {len(blocked)}" + (f"  live pages bad: {len(live_bad)}" if live else ""))
    for url, code, _ in blocked:
        print(f"  check by hand: {url} ({code})")
    return not internal_bad and not broken and not live_bad


if __name__ == "__main__":
    sys.exit(0 if main("--live" in sys.argv) else 1)
