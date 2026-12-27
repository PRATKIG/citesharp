"""Score how ready a web page is for AI search engines."""

from __future__ import annotations

import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urljoin

from .checks import Report, Result, Site, grade
from .page import read

__version__ = "0.1.0"
__all__ = ["Report", "Result", "Site", "audit", "audit_html", "grade", "read"]

USER_AGENT = "citesharp/0.1 (+https://github.com/PRATKIG/citesharp)"
MAX_BYTES = 10 * 1024 * 1024


def _get(url: str, timeout: float) -> tuple[int, str, str, str]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        reply = urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as error:
        reply = error
    with reply:
        charset = reply.headers.get_content_charset() or "utf-8"
        try:
            text = reply.read(MAX_BYTES).decode(charset, errors="replace")
        except LookupError:
            text = ""
        return reply.status, reply.url or url, reply.headers.get("X-Robots-Tag", ""), text


def audit(url: str, *, timeout: float = 15) -> Report:
    """Fetch a page with its robots.txt and llms.txt, then score it. Raises OSError on failure."""
    status, final, x_robots, html = _get(url, timeout)
    if status >= 400:
        raise OSError(f"{url} returned HTTP {status}")
    robots_status, _, _, robots_text = _get(urljoin(final, "/robots.txt"), timeout)
    if robots_status >= 500:  # RFC 9309: an unreachable robots.txt means crawlers stay away
        robots_text = "User-agent: *\nDisallow: /"
    elif robots_status >= 400:
        robots_text = ""
    llms_status, _, _, llms_text = _get(urljoin(final, "/llms.txt"), timeout)
    has_llms = llms_status == 200 and llms_text.lstrip("\ufeff \n").startswith("#")
    return grade(Site(read(html), final, robots_text, has_llms, x_robots))


def audit_html(path: str | Path) -> Report:
    """Score a local file. Checks that need a live site are left out."""
    return grade(Site(read(Path(path).read_text(encoding="utf-8")), str(path)))
