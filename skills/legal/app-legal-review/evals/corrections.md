# Corrections

Real uses of the skill, newest last (format: skill-builder's `references/evals-format.md`).

## 2026-12-29: seed case, a personal finance web app, done by hand without the skill

- Prompt: "revisa os Termos e a Política contra o código e corrige o que estiver errado" (a web app with accounts, subscription, AI and e-mails, in Portuguese, with Spanish and English on the way).
- What happened: the first pass fixed the texts, and four later reviews still found:
  1. The box for tips by e-mail was discarded, and later a "yes" was accepted before the person proved to own the address.
  2. No acceptance was stored, and who came in with a social login never saw the texts.
  3. The policy gave no time limit for the access history. Once one was set, the expired sessions turned out to keep the same date, IP and browser.
  4. The copy made before each database update had no age limit.
  5. The FAQ, the deletion dialog and the e-mails promised something different from the policy.
  6. Deleting the account lost the paid time, and no text said so.
  7. A new version of the text would have given people two notices in a row.
- What should have happened: the inventory from the code first, both comparisons, and every place that makes a promise read in the first pass.
- Lesson (not yet confirmed by the user): inventory before texts, look for the same data in a second place, and follow each choice from the screen to the sender.

## 2026-12-29: smoke run on the seed app, with and without the skill

- Prompt: "revisa os termos de uso e a política de privacidade desse app contra o código e me diz o que falta antes de eu lançar a versão nova dos textos" (the app as it was before the seed review).
- What happened: without the skill, 17 findings; with it, 35 open items. Only the run with the skill found the expired sessions, the values kept by old data fixes after an account is deleted, the unsubscribe link that asked for a login, and the promises in the deletion e-mails and in the search description. But 16 items came under "Antes de publicar", with no order to start from, and only the run without it asked what the tag manager loads.
- What should have happened: the same coverage, with a short list of where to begin.
- Lesson (not yet confirmed by the user): open the report with 3 to 5 items, cap each item, and ask about what is set outside the repo.

## 2026-12-29: first game, an offline story game for the stores

- Prompt: "meu jogo vai pra Google Play e App Store, o que falta de termos, privacidade e LGPD?"
- What happened: it found that the supplier of the generated voices forbids an audience the game has, which the checklist did not ask about. A planned purchase and the sentences with no proof had no place in the report.
- What should have happened: the checklist asks for the supplier's terms, and the report has a place for both.
- Lesson (not yet confirmed by the user): read the license of what AI generated; plans are reviewed as "before turning on".

## 2026-12-29: second run on the seed app, after the edits above

- Prompt: the same as the first run on the seed app.
- What happened: the report opened with 5 items to start from and no item passed 53 words, but "Antes de publicar" still had 20, because any false sentence went there, a hidden demo page included.
- What should have happened: only what weighs on money, data, a right, a license or a legal demand holds the launch.
- Lesson (not yet confirmed by the user): a small error of wording is "Em seguida". Edited after this run, so no run has tested it yet.
