# Giving the points

Each point of step 2 gets a whole number from 0 to 4:

| Points | Meaning |
|---|---|
| 4 | You looked, and quote the line or name the check that shows it is right |
| 3 | One finding with a small consequence |
| 2 | Several small findings, or one that makes some runs come out wrong |
| 1 | Fails in the main use of the skill |
| 0 | Absent, empty, or wrong from start to end |

One finding lowers one point, the one it harms most: a script that misses what the text promises counts in scripts, not again in truth. Between two numbers, give the lower one. No finding and nothing to quote is not a 4: a section that exists and says nothing is a 0.

What sets the number at each point:

- **loading**: 0 when the sentences its user would type do not load it. 1 when it would load for another skill's requests.
- **following**: count only what the agent can act on. Headings, slogans and "do your best" are nothing to follow, so a skill made of them is a 0. 2 at most when a guess you had to make would change the result of a normal request, 3 when only unusual cases are left open.
- **truth**: 1 at most when something the main path uses does not exist or does not work as described. With no claims to check, because the skill says nothing, 0.
- **weight**: start from the size `check_skill.py` prints for `SKILL.md`, by the first row where both fit, then take one point off when you can quote rules said twice, history mixed with instructions, or a part that serves one branch only. An empty skill is a 0: all of it can go.

  | At most | Start at |
  |---|---|
  | 1,000 words and 3 long paragraphs | 4 |
  | 1,800 words and 8 long paragraphs | 3 |
  | 2,600 words and 15 long paragraphs | 2 |
  | anything above | 1 |

- **words**: 2 at most when one concept has two names in the instructions.
- **scripts**: `na` only when the skill has none. 1 at most when a script can give a wrong result without saying so.
- **proof**: 0 with no evals and no log. 2 at most when only the loading was tested. 4 needs scenarios for what the description promises and real uses in the log.

Then count what blocks (the script errors that are real, plus your own blocking findings) and run:

```bash
python3 -I <this-skill>/scripts/score.py loading=4 following=3 truth=4 weight=3 words=4 scripts=na proof=2 --blocks 0
```

A blocked skill stops at 59, and one that does not load or gives nothing to follow stops at 30, however good the rest is. Two readings of the same skill can differ by a few points: compare a skill with its own last version, and never take a small difference as proof that one is better.
