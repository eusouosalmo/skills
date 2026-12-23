# Corrections

## 2026-12-23: seed case, a format validator on real skills

- Prompt: run a validator that scores format over the 10 skills of this repo.
- What happened: 9 were blocked, all for lacking a "do not use" clause, with scores from 81 to 91. Its broken references were false alarms, and it missed that `reel-finish` has a `compatibility` of 626 characters, over the specification's 500.
- What should have happened: `reel-finish` flagged, the others not blocked, and the paths that belong to another skill or project told apart from broken links.
- Lesson (not confirmed yet): facts block, and patterns only point to lines to read.
- Scenario: none yet.

## 2026-12-23: the skill gets a score

- Prompt: "faz sentido a gente ter uma nota sim. Precisa só entender o caso que nao acertou e como corrigir."
- What happened: the first version had no score, because the validator above gave 100 to a skill with ten empty headings. Its content group left the sum when nobody judged it, and weighed only 15% when somebody did.
- What should have happened: a score that an empty skill cannot get.
- Lesson (confirmed by the user that a score is wanted; the way it is built, not yet): the points come from reading, all of them are required, and blocking problems are a ceiling.
- Scenario: none yet; the empty skill is the case to run after any change to the score.

## 2026-12-23: the score disagreed with the author

- Prompt: "acho as minhas de reels fracas, mas nao por nao conseguir fazer o que foram feitas para fazer. Mas sim porque me parecem que nao seguem boas praticas, nao sao enxutas". The good ones, for the author, are the published ones from two other collections.
- What happened: `reel-cut` scored 68 and the skills the author finds good 55 to 60, because size was one opinion among seven and weighed 10%.
- What should have happened: the heavy skills below the lean ones.
- Lesson (the preference is the user's; the numbers, not confirmed yet): size is measured by the script, and what the agent reads on every run weighs half of the score. After the change `reel-motion` scored 42 and `reel-script` 46, and the lean ones 57 to 66.
- Left open: good skills still bunch around 60, because the reader finds something to guess in nearly every skill.
- Scenario: none yet.
