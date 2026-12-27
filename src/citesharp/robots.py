"""robots.txt matching as described in RFC 9309."""

from __future__ import annotations

import re

# Crawlers that build the indexes AI answers cite from. Training crawlers such as GPTBot and
# ClaudeBot are separate: blocking them does not remove a site from AI search.
SEARCH_BOTS = ("OAI-SearchBot", "Claude-SearchBot", "PerplexityBot", "Googlebot", "Bingbot")

Rule = tuple[bool, str]


def parse(text: str) -> dict[str, list[Rule]]:
    groups: dict[str, list[Rule]] = {}
    agents: list[str] = []
    in_rules = False
    for line in text.splitlines():
        key, colon, value = line.split("#", 1)[0].partition(":")
        key, value = key.strip().lower(), value.strip()
        if not colon:
            continue
        if key == "user-agent":
            if in_rules:
                agents, in_rules = [], False
            agents.append(value.lower())
            groups.setdefault(value.lower(), [])
        elif key in {"allow", "disallow"}:
            in_rules = True
            if value:
                for agent in agents:
                    groups[agent].append((key == "allow", value))
    return groups


def _matches(pattern: str, path: str) -> bool:
    anchored = pattern.endswith("$")
    body = ".*".join(re.escape(part) for part in pattern.rstrip("$").split("*"))
    return re.match(body + ("$" if anchored else ""), path) is not None


def allowed(groups: dict[str, list[Rule]], agent: str, path: str) -> bool:
    """The longest matching rule wins; Allow wins a tie."""
    rules = groups.get(agent.lower(), groups.get("*", []))
    hits = [(len(pattern), allow) for allow, pattern in rules if _matches(pattern, path or "/")]
    return max(hits)[1] if hits else True
