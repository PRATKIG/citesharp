import contextlib
import io
import threading
import unittest
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from citesharp import Site, audit, audit_html, grade, read, robots
from citesharp.checks import CHECKS
from citesharp.cli import main

EXAMPLES = Path(__file__).parent.parent / "examples"


def result(site, name):
    return next(r for r in grade(site).results if r.name == name)


class Robots(unittest.TestCase):
    def can(self, text, path="/", agent="PerplexityBot"):
        return robots.allowed(robots.parse(text), agent, path)

    def test_specific_group_replaces_the_wildcard_group(self):
        text = "User-agent: *\nDisallow: /\n\nUser-agent: PerplexityBot\nAllow: /"
        self.assertTrue(self.can(text))
        self.assertFalse(self.can(text, agent="Bingbot"))

    def test_longest_rule_wins_and_allow_wins_ties(self):
        self.assertTrue(self.can("User-agent: *\nDisallow: /a\nAllow: /a/b", "/a/b/c"))
        self.assertTrue(self.can("User-agent: *\nDisallow: /a\nAllow: /a", "/a"))

    def test_wildcards_and_end_anchor(self):
        text = "User-agent: *\nDisallow: /*.pdf$"
        self.assertFalse(self.can(text, "/x/file.pdf"))
        self.assertTrue(self.can(text, "/x/file.pdf?v=1"))

    def test_stacked_agents_share_rules_and_empty_disallow_allows(self):
        self.assertFalse(self.can("User-agent: A\nUser-agent: PerplexityBot\nDisallow: /"))
        self.assertTrue(self.can("User-agent: *\nDisallow:"))


class Scoring(unittest.TestCase):
    def test_weights_add_up_to_100(self):
        self.assertEqual(sum(c[2] for c in CHECKS), 100)

    def test_examples(self):
        before, after = (audit_html(EXAMPLES / f"{n}.html").score for n in ("before", "after"))
        self.assertLess(before, 40)
        self.assertGreater(after, before + 35)

    def test_blocking_training_bots_costs_nothing(self):
        site = Site(read("<p>x</p>"), "https://a.io/", "User-agent: GPTBot\nDisallow: /")
        self.assertEqual(result(site, "AI search crawlers allowed").points, 15)

    def test_noindex_caps_a_good_page(self):
        page = read((EXAMPLES / "after.html").read_text())
        report = grade(Site(page, "https://coffee.example/", x_robots="noindex"))
        self.assertTrue(report.capped)
        self.assertEqual(report.score, 40)

    def test_unknown_checks_leave_the_score(self):
        names = {r.name for r in audit_html(EXAMPLES / "after.html").results}
        self.assertNotIn("llms.txt", names)

    def test_broken_json_ld_is_reported(self):
        page = read('<script type="application/ld+json">{oops</script>')
        self.assertIn("not valid JSON", result(Site(page), "Valid structured data").detail)

    def test_types_inside_a_graph_are_found(self):
        page = read('<script type="application/ld+json">{"@graph":[{"@type":["Person","Thing"]}]}</script>')
        self.assertEqual(page.schema_types(), {"Person", "Thing"})

    def test_dates(self):
        page = read('<time datetime="2024-01-01">x</time>')
        self.assertEqual(result(Site(page, today=date(2024, 6, 1)), "Date").points, 5)
        self.assertEqual(result(Site(page, today=date(2026, 6, 1)), "Date").points, 2.5)
        self.assertEqual(result(Site(page, today=date(2023, 6, 1)), "Date").points, 0)

    def test_own_site_is_not_a_source(self):
        page = read('<a href="https://www.a.io/x">1</a><a href="https://b.io">2</a>')
        self.assertIn("1 other", result(Site(page, "https://a.io/"), "Links to sources").detail)

    def test_min_score_sets_the_exit_code(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main([str(EXAMPLES / "before.html"), "--json", "--min-score", "90"]), 1)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        found = {"/": (EXAMPLES / "after.html").read_bytes(), "/llms.txt": b"# Coffee"}
        self.send_response(200 if self.path in found else 404)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(found.get(self.path, b"<h1>404</h1>"))

    def log_message(self, *args):
        pass


class Live(unittest.TestCase):
    def test_audit_over_http(self):
        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            report = audit(f"http://127.0.0.1:{server.server_port}/")
            with self.assertRaises(OSError):
                audit(f"http://127.0.0.1:{server.server_port}/missing")
        finally:
            server.shutdown()
            server.server_close()
        points = {r.name: r.points for r in report.results}
        self.assertEqual(points["llms.txt"], 3)
        self.assertEqual(points["AI search crawlers allowed"], 15)  # no robots.txt means no limits


if __name__ == "__main__":
    unittest.main()
