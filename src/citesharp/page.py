"""Pull the facts the checks need out of an HTML page."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from html.parser import HTMLParser

HIDDEN = {"script", "style", "noscript", "template", "svg"}
HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}


@dataclass
class Page:
    title: str = ""
    lang: str = ""
    canonical: str = ""
    metas: dict[str, str] = field(default_factory=dict)
    headings: list[tuple[int, str]] = field(default_factory=list)
    paragraphs: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    lists_and_tables: int = 0
    times: list[str] = field(default_factory=list)
    schemas: list[dict] = field(default_factory=list)
    broken_schemas: int = 0
    text: str = ""

    @property
    def words(self) -> int:
        return len(self.text.split())

    def schema_types(self) -> set[str]:
        found: set[str] = set()
        for item in self.schemas:
            kind = item.get("@type", [])
            found.update(kind if isinstance(kind, list) else [kind])
        return found

    def schema_value(self, key: str):
        return next((item[key] for item in self.schemas if item.get(key)), None)


class _Reader(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.page = Page()
        self.hidden: list[str] = []
        self.capture: str | None = None
        self.buffer: list[str] = []
        self.words: list[str] = []
        self.ld_json = False

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        page = self.page
        if tag in HIDDEN:
            self.hidden.append(tag)
            self.ld_json = tag == "script" and a.get("type", "").lower() == "application/ld+json"
            if self.ld_json:
                self.buffer = []
        elif tag == "html":
            page.lang = a.get("lang", "")
        elif tag == "meta":
            name = (a.get("name") or a.get("property") or "").lower()
            if name:
                page.metas.setdefault(name, a.get("content", "").strip())
        elif tag == "link" and "canonical" in a.get("rel", "").lower().split():
            page.canonical = a.get("href", "")
        elif tag == "a" and a.get("href"):
            page.links.append(a["href"])
        elif tag in {"ul", "ol", "table"}:
            page.lists_and_tables += 1
        elif tag == "time" and a.get("datetime"):
            page.times.append(a["datetime"])
        if tag in HEADINGS or tag in {"p", "title"}:
            self._finish()
            self.capture, self.buffer = tag, []
        self.words.append(" ")

    def handle_endtag(self, tag):
        if self.hidden and tag == self.hidden[-1]:
            self.hidden.pop()
            if self.ld_json:
                self._schema("".join(self.buffer))
                self.ld_json, self.buffer = False, []
        elif tag == self.capture:
            self._finish()
        self.words.append(" ")

    def handle_data(self, data):
        if self.ld_json or (self.capture and not self.hidden):
            self.buffer.append(data)
        if not self.hidden and self.capture != "title":
            self.words.append(data)

    def _finish(self) -> None:
        text = " ".join("".join(self.buffer).split())
        if self.capture == "title":
            self.page.title = self.page.title or text
        elif self.capture == "p" and text:
            self.page.paragraphs.append(text)
        elif self.capture in HEADINGS:
            self.page.headings.append((int(self.capture[1]), text))
        self.capture, self.buffer = None, []

    def _schema(self, raw: str) -> None:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            self.page.broken_schemas += 1
            return
        stack = [data]
        while stack:
            item = stack.pop()
            if isinstance(item, list):
                stack.extend(item)
            elif isinstance(item, dict):
                if "@type" in item:
                    self.page.schemas.append(item)
                stack.extend(v for v in item.values() if isinstance(v, (dict, list)))


def read(html: str) -> Page:
    reader = _Reader()
    reader.feed(html)
    reader.close()
    reader._finish()
    reader.page.text = " ".join("".join(reader.words).split())
    return reader.page
