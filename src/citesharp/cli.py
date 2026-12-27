from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from . import Report, __version__, audit, audit_html


def render(report: Report, top: int) -> str:
    lines = [f"{report.url}", f"Score {report.score}/100 ({report.band})"]
    if report.capped:
        lines.append("Capped: AI search crawlers cannot index this page.")
    area = ""
    for result in report.results:
        if result.area != area:
            area = result.area
            rows = [r for r in report.results if r.area == area]
            lines += ["", f"{area}  {sum(r.points for r in rows):g}/{sum(r.out_of for r in rows)}"]
        mark = "+" if result.points == result.out_of else "-" if not result.points else "~"
        lines.append(f"  {mark} {result.name:<32} {result.points:>4g}/{result.out_of:<3} {result.detail}")
    if fixes := report.fixes()[:top]:
        lines += ["", "Fix first"]
        lines += [f"  {i}. {r.fix} (+{r.out_of - r.points:g})" for i, r in enumerate(fixes, 1)]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="citesharp", description="Score a page for AI search readiness.")
    parser.add_argument("pages", nargs="+", help="URLs or local HTML files")
    parser.add_argument("--json", action="store_true", help="print JSON")
    parser.add_argument("--top", type=int, default=5, help="number of fixes to show (default 5)")
    parser.add_argument("--min-score", type=int, default=0, help="exit with 1 if a page scores lower; for CI")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)

    reports, failed = [], False
    for page in args.pages:
        try:
            reports.append(audit(page) if page.startswith(("http://", "https://")) else audit_html(page))
        except OSError as error:
            print(f"citesharp: {error}", file=sys.stderr)
            failed = True
    if args.json:
        print(json.dumps([{**asdict(r), "band": r.band} for r in reports], indent=2, ensure_ascii=False))
    else:
        print("\n\n".join(render(r, args.top) for r in reports))
    return int(failed or any(r.score < args.min_score for r in reports))
