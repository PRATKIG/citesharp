"""The scoring rubric. Every check is a small function that returns points and a reason."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from itertools import pairwise
from urllib.parse import urlsplit

from . import robots
from .page import Page

BLOCKED_CAP = 40


@dataclass
class Site:
    """What was fetched. None means "not looked up", so the check is left out of the score."""

    page: Page
    url: str = ""
    robots_txt: str | None = None
    llms_txt: bool | None = None
    x_robots: str = ""
    today: date | None = None


@dataclass
class Result:
    area: str
    name: str
    points: float
    out_of: int
    detail: str
    fix: str = ""


CHECKS: list[tuple[str, str, int, str, Callable]] = []


def check(area: str, name: str, out_of: int, fix: str):
    def register(function: Callable):
        CHECKS.append((area, name, out_of, fix, function))
        return function

    return register


def _path(url: str) -> str:
    parts = urlsplit(url)
    return (parts.path or "/") + (f"?{parts.query}" if parts.query else "")


@check("Access", "AI search crawlers allowed", 15, "Allow the blocked crawlers in robots.txt.")
def crawlers(site: Site):
    if site.robots_txt is None:
        return None
    groups = robots.parse(site.robots_txt)
    blocked = [b for b in robots.SEARCH_BOTS if not robots.allowed(groups, b, _path(site.url))]
    share = 1 - len(blocked) / len(robots.SEARCH_BOTS)
    return share, f"blocked: {', '.join(blocked)}" if blocked else "all allowed"


@check("Access", "Indexable", 10, "Remove noindex from the robots meta tag and X-Robots-Tag header.")
def indexable(site: Site):
    directives = f"{site.page.metas.get('robots', '')},{site.x_robots}".lower()
    blocked = bool(re.search(r"\b(noindex|none)\b", directives))
    return (0, "noindex is set") if blocked else (1, "no noindex")


@check("Access", "Text present without JavaScript", 5, "Render the main content on the server.")
def server_rendered(site: Site):
    return min(site.page.words / 100, 1), f"{site.page.words} words in the HTML"


@check("Structure", "Title", 5, "Write a unique title of 15 to 65 characters.")
def title(site: Site):
    size = len(site.page.title)
    return (1 if 15 <= size <= 65 else 0.5 if size else 0), f"{size} characters"


@check("Structure", "Meta description", 4, "Add a description of 50 to 170 characters.")
def description(site: Site):
    size = len(site.page.metas.get("description", ""))
    return (1 if 50 <= size <= 170 else 0.5 if size else 0), f"{size} characters"


@check("Structure", "Single H1", 5, "Use exactly one H1 that states the topic.")
def single_h1(site: Site):
    count = sum(level == 1 and bool(text) for level, text in site.page.headings)
    return (1 if count == 1 else 0.4 if count else 0), f"{count} found"


@check("Structure", "Heading order", 4, "Do not skip heading levels, such as H2 to H4.")
def heading_order(site: Site):
    levels = [level for level, _ in site.page.headings]
    if len(levels) < 2:
        return 0, "fewer than two headings"
    skips = sum(b - a > 1 for a, b in pairwise(levels))
    return max(0, 1 - skips / 3), f"{skips} skipped"


@check("Structure", "Lists or tables", 3, "Put comparisons in a table and steps in a list.")
def lists(site: Site):
    return min(site.page.lists_and_tables, 1), f"{site.page.lists_and_tables} found"


@check("Structure", "Language and canonical", 4, "Set <html lang> and a canonical link.")
def language(site: Site):
    found = [n for n, v in (("lang", site.page.lang), ("canonical", site.page.canonical)) if v]
    return len(found) / 2, " and ".join(found) or "neither set"


@check("Evidence", "Answer near the top", 6, "Open with a direct answer of 15 to 80 words.")
def answer_first(site: Site):
    first = next((p for p in site.page.paragraphs if len(p.split()) >= 8), "")
    size = len(first.split())
    return (1 if 15 <= size <= 80 else 0.4 if size else 0), f"first real paragraph: {size} words"


@check("Evidence", "Specific numbers", 6, "Back claims with figures, dates or measurements.")
def numbers(site: Site):
    count = len(re.findall(r"(?<![\w.])[$€£]?\d[\d,.]*(?:\s?%|\b)", " ".join(site.page.paragraphs)))
    return min(count / 5, 1), f"{count} in the prose"


@check("Evidence", "Links to sources", 7, "Link to the original source of important claims.")
def sources(site: Site):
    own = urlsplit(site.url).hostname or urlsplit(site.page.canonical).hostname or ""
    hosts = {urlsplit(link).hostname for link in site.page.links if link.startswith("http")}
    outside = {h for h in hosts if h and h.removeprefix("www.") != own.removeprefix("www.")}
    return min(len(outside) / 3, 1), f"{len(outside)} other sites linked"


@check("Evidence", "Depth", 6, "Cover the topic fully; very short pages leave little to quote.")
def depth(site: Site):
    return min(site.page.words / 600, 1), f"{site.page.words} words"


@check("Identity", "Valid structured data", 7, "Add JSON-LD that matches what the page shows.")
def structured_data(site: Site):
    types = sorted(site.page.schema_types())
    if site.page.broken_schemas:
        return 0.3 if types else 0, f"{site.page.broken_schemas} block(s) are not valid JSON"
    return (1, ", ".join(types[:4])) if types else (0, "none")


@check("Identity", "Named author or organisation", 5, "Name the author, on the page and in JSON-LD.")
def author(site: Site):
    if site.page.schema_value("author") or site.page.metas.get("author"):
        return 1, "author named"
    known = site.page.schema_types() & {"Organization", "Person", "LocalBusiness"}
    return (0.6, "organisation only") if known else (0, "none")


@check("Identity", "Date", 5, "Show a published or updated date and add dateModified.")
def freshness(site: Site):
    page = site.page
    raw = [page.schema_value("dateModified"), page.schema_value("datePublished"),
           page.metas.get("article:modified_time"), page.metas.get("article:published_time"), *page.times]
    days = []
    for value in raw:
        try:
            days.append(date.fromisoformat(str(value)[:10]))
        except ValueError:
            continue
    today = site.today or date.today()
    days = [d for d in days if d <= today]
    if not days:
        return 0, "no machine-readable date"
    age = (today - max(days)).days
    return (1 if age <= 365 else 0.5), f"updated {age} days ago"


@check("Identity", "llms.txt", 3, "Publish /llms.txt. Few crawlers use it, so do this last.")
def llms(site: Site):
    return None if site.llms_txt is None else (int(site.llms_txt), "found" if site.llms_txt else "missing")


@dataclass
class Report:
    url: str
    score: int
    capped: bool
    results: list[Result]

    @property
    def band(self) -> str:
        return next(name for floor, name in ((85, "strong"), (65, "good"), (40, "weak"), (0, "poor"))
                    if self.score >= floor)

    def fixes(self) -> list[Result]:
        lost = [r for r in self.results if r.out_of - r.points >= 0.5]
        return sorted(lost, key=lambda r: r.points - r.out_of)


def grade(site: Site) -> Report:
    results = []
    for area, name, out_of, fix, function in CHECKS:
        outcome = function(site)
        if outcome is not None:
            share, detail = outcome
            results.append(Result(area, name, round(share * out_of, 1), out_of, detail, fix))
    score = round(100 * sum(r.points for r in results) / sum(r.out_of for r in results))
    # A page that search crawlers cannot index is not nearly ready, however tidy its markup.
    blocked = any(r.name in {"Indexable", "AI search crawlers allowed"} and not r.points for r in results)
    capped = blocked and score > BLOCKED_CAP
    return Report(site.url, BLOCKED_CAP if capped else score, capped, results)
