#!/usr/bin/env python3
"""Turns the seven judged points into a score from 0 to 100. It judges nothing by itself.

Usage:
    python3 -I score.py loading=4 following=3 truth=4 weight=2 words=4 scripts=na proof=1 --blocks 0

Each point is 0 to 4, by the scale in references/score.md, and all seven are required: a score
with a point missing would hide what nobody looked at. Only 'scripts' accepts 'na'.
Python 3.9+, standard library only.
"""

import argparse
import sys

# How much each point is worth, adding up to 100. What the agent reads on every run (following and
# weight) holds half: a dense skill can work and still be hard to follow, change and trust. Proof is
# small because most published skills leave their tests out.
WEIGHTS = {"loading": 15, "following": 25, "truth": 15, "weight": 25, "words": 5, "scripts": 10, "proof": 5}
OPTIONAL = {"scripts"}
TOP = 4
# Ceilings: a good average cannot hide one of these.
USELESS_CEILING = 30  # nothing to follow, or never loads
BLOCKED_CEILING = 59  # something must be fixed before publishing


def main() -> int:
    parser = argparse.ArgumentParser(description="Turns the seven judged points into a score from 0 to 100.")
    parser.add_argument("points", nargs="+", metavar="point=0-4")
    parser.add_argument("--blocks", type=int, required=True, help="how many problems block the skill")
    args = parser.parse_args()

    points = {}
    for item in args.points:
        name, _, raw = item.partition("=")
        if name not in WEIGHTS or name in points:
            parser.error(f"unknown or repeated point '{name}'; the points are {', '.join(WEIGHTS)}")
        if raw == "na" and name in OPTIONAL:
            points[name] = None
        elif raw in {str(n) for n in range(TOP + 1)}:
            points[name] = int(raw)
        else:
            parser.error(f"'{item}': use a whole number from 0 to {TOP}" + (" or na" if name in OPTIONAL else ""))
    missing = [name for name in WEIGHTS if name not in points]
    if missing:
        parser.error(f"no score without judging every point; missing: {', '.join(missing)}")
    if args.blocks < 0:
        parser.error("--blocks cannot be negative")

    judged = {name: value for name, value in points.items() if value is not None}
    total = sum(WEIGHTS[name] for name in judged)
    score = round(100 * sum(WEIGHTS[name] * value for name, value in judged.items()) / (total * TOP))
    ceiling, reason = 100, ""
    if args.blocks:
        ceiling, reason = BLOCKED_CEILING, f"{args.blocks} blocking"
    if not points["loading"] or not points["following"]:
        ceiling, reason = USELESS_CEILING, "does not load or gives nothing to follow"

    print(f"{min(score, ceiling)}/100" + (f" (held at {ceiling}: {reason}; the points alone give {score})" if score > ceiling else ""))
    # What each point costs, so the user sees where the score can grow.
    for name in sorted(judged, key=lambda n: WEIGHTS[n] * (TOP - judged[n]), reverse=True):
        lost = round(100 * WEIGHTS[name] * (TOP - judged[name]) / (total * TOP))
        print(f"  {name:<10} {judged[name]}/{TOP}" + (f"  costs {lost}" if lost else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
