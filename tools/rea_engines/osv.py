"""Query OSV (https://osv.dev) for known vulnerabilities and rate them.

Standard library only. ``query`` takes package or commit queries and returns
the vulnerability records that affect each one. ``rate`` gives a record's
severity: the advisory database's own rating when it has one (GHSA records
carry ``database_specific.severity``), otherwise the CVSS v3 base score
computed from the vector, otherwise the rating of a GHSA alias, otherwise
``unrated``.

A network or protocol failure raises OsvError; callers report indeterminate.
"""

from __future__ import annotations

import json
import math
import urllib.error
import urllib.request
from typing import Callable

API = "https://api.osv.dev/v1"
TIMEOUT_SECONDS = 60
BATCH = 500
ORDER = {"unrated": 0, "low": 1, "moderate": 2, "high": 3, "critical": 4}


class OsvError(Exception):
    """OSV could not be queried; the audit is indeterminate."""


Transport = Callable[[str, "dict | None"], dict]


def _http(url: str, body: dict | None) -> dict:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method="POST" if body is not None else "GET",
                                     headers={"Content-Type": "application/json",
                                              "User-Agent": "evo-rea-engines/1"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as reply:  # fixed https base
            return json.loads(reply.read(64 * 1024 * 1024))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise OsvError(f"OSV request {url} failed: {exc}") from exc


def query(queries: list[dict], transport: Transport = _http) -> list[list[dict]]:
    """Vulnerability records for each query, in query order."""
    ids_per_query: list[list[str]] = []
    for start in range(0, len(queries), BATCH):
        chunk = queries[start:start + BATCH]
        reply = transport(f"{API}/querybatch", {"queries": chunk})
        results = reply.get("results")
        if not isinstance(results, list) or len(results) != len(chunk):
            raise OsvError("OSV querybatch returned a malformed reply")
        for result in results:
            vulns = (result or {}).get("vulns") or []
            if (result or {}).get("next_page_token"):
                raise OsvError("OSV paginated a querybatch result; the reply is incomplete")
            ids_per_query.append([v["id"] for v in vulns if isinstance(v, dict) and v.get("id")])
    cache: dict[str, dict] = {}
    for vid in sorted({i for ids in ids_per_query for i in ids}):
        cache[vid] = transport(f"{API}/vulns/{vid}", None)
    return [[cache[i] for i in ids] for ids in ids_per_query]


def _word(value: str) -> str | None:
    value = value.strip().lower()
    if value in {"medium", "moderate"}:
        return "moderate"
    return value if value in ORDER and value != "unrated" else None


def cvss3_base(vector: str) -> float | None:
    """CVSS v3.0/v3.1 base score from a vector string, or None."""
    parts = dict(p.split(":", 1) for p in vector.split("/")[1:] if ":" in p)
    weights = {
        "AV": {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2},
        "AC": {"L": 0.77, "H": 0.44},
        "UI": {"N": 0.85, "R": 0.62},
        "C": {"H": 0.56, "L": 0.22, "N": 0.0},
        "I": {"H": 0.56, "L": 0.22, "N": 0.0},
        "A": {"H": 0.56, "L": 0.22, "N": 0.0},
    }
    try:
        if not vector.startswith("CVSS:3"):
            return None
        scope_changed = parts["S"] == "C"
        pr = {"N": 0.85, "L": 0.68 if scope_changed else 0.62, "H": 0.5 if scope_changed else 0.27}[parts["PR"]]
        av, ac, ui = weights["AV"][parts["AV"]], weights["AC"][parts["AC"]], weights["UI"][parts["UI"]]
        c, i, a = weights["C"][parts["C"]], weights["I"][parts["I"]], weights["A"][parts["A"]]
    except KeyError:
        return None
    iss = 1 - (1 - c) * (1 - i) * (1 - a)
    impact = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15 if scope_changed else 6.42 * iss
    exploitability = 8.22 * av * ac * pr * ui
    if impact <= 0:
        return 0.0
    raw = 1.08 * (impact + exploitability) if scope_changed else impact + exploitability

    def roundup(x: float) -> float:
        integer = round(x * 100000)
        return integer / 100000.0 if integer % 10000 == 0 else (math.floor(integer / 10000) + 1) / 10.0

    return roundup(min(raw, 10))


def score_word(score: float) -> str:
    if score >= 9.0:
        return "critical"
    if score >= 7.0:
        return "high"
    if score >= 4.0:
        return "moderate"
    return "low"


def _own_rating(record: dict) -> str | None:
    word = _word(str((record.get("database_specific") or {}).get("severity", "")))
    if word:
        return word
    for affected in record.get("affected") or []:
        word = _word(str((affected.get("ecosystem_specific") or {}).get("severity", "")))
        if word:
            return word
    best: float | None = None
    for item in record.get("severity") or []:
        if str(item.get("type", "")).startswith("CVSS_V3"):
            score = cvss3_base(str(item.get("score", "")))
            if score is not None:
                best = score if best is None else max(best, score)
    return score_word(best) if best is not None else None


def rate(record: dict, transport: Transport = _http) -> str:
    """'critical', 'high', 'moderate', 'low' or 'unrated'."""
    own = _own_rating(record)
    if own:
        return own
    for alias in record.get("aliases") or []:
        if str(alias).startswith("GHSA-"):
            try:
                rated = _own_rating(transport(f"{API}/vulns/{alias}", None))
            except OsvError:
                rated = None
            if rated:
                return rated
    return "unrated"
