"""Small facts about a stored report, computed for the results views."""

from __future__ import annotations

import re

_URL_RE = re.compile(r"https?://[^\s<>\"'`\]\)]+", re.IGNORECASE)
_TRAILING = ".,;:!?*_"


def count_links(text: str) -> int:
    """Count the distinct web addresses in a report.

    A report repeats the same address in its body and its reference list, and
    the letters "http" also appear in ordinary prose. Counting occurrences of
    those letters overstated what a report cites. This counts each address
    once. It is a count of links, not a judgment that each one supports a claim.
    """
    return len({match.rstrip(_TRAILING).lower() for match in _URL_RE.findall(text or "")})
