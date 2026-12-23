#!/usr/bin/env python3
"""Tests for score.py. Run: python3 scripts/test_score.py"""

import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("score.py")
FULL = dict(loading=4, following=4, truth=4, weight=4, words=4, scripts=4, proof=4)


def run(blocks=0, **changes):
    points = [f"{k}={v}" for k, v in {**FULL, **changes}.items() if v != ""]
    done = subprocess.run([sys.executable, "-I", SCRIPT, *points, "--blocks", str(blocks)], capture_output=True, text=True)
    return done.returncode, int(done.stdout.split("/")[0]) if done.stdout else None


class Score(unittest.TestCase):
    def test_scale(self):
        self.assertEqual(run(), (0, 100))
        self.assertEqual(run(**{k: 0 for k in FULL}), (0, 0))
        self.assertEqual(run(weight=2), (0, 88))

    def test_a_skill_with_nothing_to_follow_stays_low(self):
        self.assertEqual(run(following=0), (0, 30))
        self.assertEqual(run(loading=0), (0, 30))

    def test_a_blocked_skill_stays_under_sixty(self):
        self.assertEqual(run(blocks=1), (0, 59))
        self.assertEqual(run(blocks=1, following=1, loading=1, truth=1), (0, 59))
        self.assertEqual(run(blocks=1, following=1, loading=1, truth=1, weight=1), (0, 40))

    def test_no_scripts_leaves_the_sum(self):
        self.assertEqual(run(scripts="na"), (0, 100))

    def test_nothing_is_scored_without_judging(self):
        for changes in ({"truth": ""}, {"following": "na"}, {"proof": 5}, {"words": "3.5"}):
            with self.subTest(changes):
                self.assertEqual(run(**changes), (2, None))


if __name__ == "__main__":
    unittest.main()
