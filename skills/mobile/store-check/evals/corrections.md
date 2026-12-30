# Corrections

The apps are not named: one is private, and the other did not ask to be reviewed.

## 2026-12-29: seed case, a finished build reviewed by hand

- Prompt: "see what my app lacks to meet all the terms of the store".
- What happened: a second reader, with a fresh context, proved several errors from the sources. When two official texts disagreed, the kinder one had settled it. Texts written for the person to copy held numbers and adjectives with no proof. A task that only the console shows was missing.
- What should have happened: proof or unknown for each item, both texts quoted, and the ready texts checked like any other claim.
- Lesson: the rules at the top, step 6 and the second reader.
- Scenario: none in the repo, because the app is private.

## 2026-12-29: a second app, with and without the skill

- Prompt: "What is missing for this app to meet the terms of Google Play and the App Store?", from the source only.
- What happened: **both** runs found the main problems. Only the run with the skill said item by item what is unknown, listed the dates, covered the age rating in Brazil and left texts ready to copy. Only the run without it looked at the release commands, at the permissions brought by plugins, at two rules of Apple's for some categories and countries, and at the version number.
- What should have happened: the run with the skill looks there too.
- Lesson: read the release tools and the plugins' manifests, open the live store pages of an app already published, and call it a *risk* when a live version already passed with it. Added, all but the version number; not run again on that app.
- Scenario: 1.

## 2026-12-29: rows read and not reported

- What happened: in blind runs, rows of the checklists did not reach the report. A picture that nobody had made came out after "go row by row" was added. Two rows about a step that comes later were missed twice: a run that asks "what is missing now" had no place for them.
- Lesson: change the place, not the sentence. The report has a part, *the road*, made of the stages ahead and of the plans. In the next blind run both came out, in that part.
- Left open: rows may still be skipped. If it comes back, ask for the list of rows with no verdict before the report.
- Scenario: 3.

## 2026-12-29: the script told a lie about damaged files

- Prompt: run `inspect_build.py` on damaged files of many kinds.
- What happened: with four damaged manifests it ended well and printed an empty list of permissions, which reads as "asks for nothing". Two damaged `.ipa` files broke it, one bad library hid all the rest, and `.APK` in capitals was refused.
- Lesson: facts come only from a manifest that was read whole. `scripts/test_inspect_build.py` holds the cases.

## 2026-12-29: decisions already taken were opened again

- What happened: the report asked again about things that the project's own documents had settled.
- What should have happened: those documents are read first, and what they settle is shown as `decided`, with its source.
- Lesson (confirmed by the user): steps 1, 5 and 8. A short run afterwards showed both a risk and a choice as decided, with their lines.
- Scenario: 2.

## 2026-12-29: the answers were ready, and the console still stopped the work

- Prompt: fill in the forms of a new app with the answers that the check had prepared.
- What happened: the forms were in an order that the console does not take, and three questions that only the person can answer came up halfway: the rating body's terms, a confirmation about the laws on children, and the AI label of the pictures.
- Lesson: the order and the three questions are now in the Forms part of the Google Play checklist, marked as seen in the console.
- Scenario: none yet.

## Trigger test, 2026-12-29

Three near-misses, none loaded it. Of the three prompts that should, `skill-creator`'s `run_eval.py`, which stands the skill in as a command, saw one. With the skill truly installed, the other two called it as their first action. One run each.
