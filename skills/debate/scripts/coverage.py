"""Check the verified openings, cross-reviews and rebuttals in a JSON ledger on stdin."""
from itertools import permutations
import json
import sys


def coverage(ledger):
    roster = ledger["roster"]
    if not isinstance(roster, list) or not all(isinstance(p, str) and p.strip() for p in roster):
        raise ValueError("roster must be a list of model IDs")
    if len(set(roster)) != len(roster):
        raise ValueError("use distinct model IDs in the roster")

    def members(field, eligible):
        values = ledger[field]
        if not isinstance(values, list) or not all(p in eligible for p in values):
            raise ValueError(f"ineligible participant in {field}")
        return set(values)

    openings = members("openings", roster)
    authors = [p for p in roster if p in openings]
    pairs = list(permutations(authors, 2))
    reviews = ledger["reviews"]
    if not isinstance(reviews, list) or not all(isinstance(r, list) and tuple(r) in pairs for r in reviews):
        raise ValueError("each review must link two different verified proposers")
    reviewed = {tuple(r) for r in reviews}
    rebuttals = members("rebuttals", {author for _, author in reviewed})
    missing = {
        "openings": [p for p in roster if p not in openings],
        "reviews": [pair for pair in pairs if pair not in reviewed],
        "rebuttals": [p for p in authors if p not in rebuttals] if pairs else [],
    }
    if len(openings) < 2:
        status = "insufficient_openings"
    elif any(missing.values()):
        status = "partial"
    else:
        status = "complete"
    return {"status": status, "missing": missing}


if __name__ == "__main__":
    try:
        print(json.dumps(coverage(json.load(sys.stdin)), ensure_ascii=False))
    except (KeyError, TypeError, ValueError) as error:
        sys.exit(f"invalid ledger: {error}")
