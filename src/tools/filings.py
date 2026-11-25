"""filings: turn a filing into searchable text and find facts with their page.

    python -m src.tools.filings to-text companies/MRNO/raw/20-F_2025.htm
    python -m src.tools.filings find companies/MRNO/raw/20-F_2025.txt "tax losses" [--context 2]

`to-text` writes <name>.txt next to the source. Table rows stay on one line,
cells separated by " | ". Page labels (e.g. "F-41" or "10") stay on their own
line at the bottom of each page, as in the printed filing.

`find` prints each match as  p.<page> | line <n> | <text>, ready to cite as
    source: "filing:<file> p.<page>"

Filings are untrusted input: this module only parses text and never executes
anything from the document.
"""

from __future__ import annotations

import argparse
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

PAGE_LABEL = re.compile(r"(?:F-\d{1,3}|\d{1,3})")


class _Html2Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.out: list[str] = []
        self.skip = 0
        self.tr = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        if tag == "tr":
            self.tr += 1
            self.out.append("\n")
        elif tag in ("td", "th"):
            self.out.append(" | ")
        elif tag in ("p", "div", "br", "li", "h1", "h2", "h3", "h4", "table"):
            self.out.append(" " if self.tr else "\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip -= 1
        if tag == "tr":
            self.tr = max(0, self.tr - 1)
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data.replace("\n", " ") if self.tr else data)


def html_to_text(html: str) -> str:
    p = _Html2Text()
    p.feed(html)
    t = "".join(p.out).replace("\xa0", " ")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"(?:[ \t]*\|[ \t]*)+", " | ", t)
    t = re.sub(r"\$ \| ", "$", t)
    t = re.sub(r" \| \)", ")", t)
    return re.sub(r"\n[ |]*(?=\n)", "", t)


def to_text(path: Path) -> Path:
    if path.suffix.lower() not in (".htm", ".html"):
        raise SystemExit(f"to-text supports .htm/.html; for PDFs use the pdf skill: {path}")
    out = path.with_suffix(".txt")
    out.write_text(html_to_text(path.read_text(encoding="utf-8", errors="replace")), encoding="utf-8")
    return out


def page_index(lines: list[str]) -> list[str | None]:
    """Page label for every line: the next page label at or below it."""
    labels: list[str | None] = [None] * len(lines)
    current = None
    for i in range(len(lines) - 1, -1, -1):
        s = lines[i].strip()
        if PAGE_LABEL.fullmatch(s):
            current = s
        labels[i] = current
    return labels


def find(path: Path, pattern: str, context: int = 0, limit: int = 30) -> list[str]:
    lines = path.read_text(encoding="utf-8").split("\n")
    pages = page_index(lines)
    rx = re.compile(pattern, re.IGNORECASE)
    hits = []
    for i, line in enumerate(lines):
        if rx.search(line):
            lo, hi = max(0, i - context), min(len(lines), i + context + 1)
            text = " / ".join(x.strip() for x in lines[lo:hi])
            hits.append(f"p.{pages[i] or '?'} | line {i + 1} | {text[:400]}")
            if len(hits) >= limit:
                break
    return hits


def main(argv=None):
    ap = argparse.ArgumentParser(description="Filing text tools")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("to-text")
    t.add_argument("path", type=Path)
    f = sub.add_parser("find")
    f.add_argument("path", type=Path)
    f.add_argument("pattern")
    f.add_argument("--context", type=int, default=0)
    f.add_argument("--limit", type=int, default=30)
    args = ap.parse_args(argv)
    if args.cmd == "to-text":
        print(f"wrote {to_text(args.path)}")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        for h in find(args.path, args.pattern, args.context, args.limit):
            print(h)


if __name__ == "__main__":
    main()
