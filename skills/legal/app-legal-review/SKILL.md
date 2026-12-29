---
name: app-legal-review
description: Reviews an app's or game's terms of use and privacy policy against its code and delivers a prioritized checklist. Use when the user asks to review, write or update legal texts (termos de uso, política de privacidade, LGPD, jurídico) or what an app legally lacks before launch.
metadata:
  status: draft
  internal: true
---

# Reviewing an app's legal texts

A legal text makes promises, and the code keeps them or breaks them. This review reads both, says where they part, and hands the owner a checklist where each item has proof and someone to act on it.

The review reads and reports. It changes text or code only when the user asked for that, or after they approve the checklist (step 6).

Three rules hold from start to end:

- **Only proven facts.** Every finding quotes the sentence and names the `file:line`, or says "not proven" and what would prove it. A company name, tax id, address, data officer, supplier contract or certification that is not in the repo becomes a question for the owner, never a filled blank.
- **Honest about the reviewer.** This is not a lawyer's review. The report says so, and names in plain words the risk that remains. No text claims a legal review that did not happen.
- **Secrets and people stay out.** Read the code, the schema and the names of the settings (`.env.example`, or the file that validates them), never `.env` or people's records. Any count needed from production goes to the owner as a read-only query. The app's vulnerabilities and its owner's private data never go into a public issue, PR or commit.

## 1. Map the app

Find in the repo, and write in a few lines:

- what it is: site, web app, mobile app, game, or several; who offers it, and in which countries and languages;
- where the texts live, their versions and dates, which version is already live (a question for the owner when the repo does not say), and every other place that makes a promise: signup, checkout, FAQ, account deletion, e-mails, cookie notice, store listing;
- who uses it, and whether a minor is likely to; whether there is an account, a payment, user content, a chat, ads, AI;
- what is planned but not built: review it too, as what must be ready before it is turned on.

With no text at all, go on: every row of step 2 becomes a gap. What only the owner knows goes to a list of questions, asked together in the report. Stop to ask only when the repo does not show which app to review.

Done when each line above has a source in the repo or is on the list of questions.

## 2. Inventory the data, from the code

Build it before judging the texts, so they do not steer what you look for. One row per kind of data: what it is, where it enters, where it is stored, who receives it, what deletes it and when.

Look in:

- the schema and migrations, forms, uploads, auth, scheduled jobs, server logs, backups;
- local storage, saved games and the permissions in the mobile manifests;
- the SDKs in the dependency files, analytics events, AI calls, e-mail and push, and every host the app calls;
- for an app with no server: what the store, the system's backup, the test programs and the support e-mail receive.

What is set outside the repo (tags in a tag manager, store forms, log retention) is a question for the owner.

Three places hide the most:

- **A time limit exists only when something runs it.** Find the job that deletes. Look for the same data in a second place: expired sessions, logs, copies made before a migration, tables where a data fix kept the old values, exports, the supplier's side.
- **Deletion leaves things behind.** Follow the deletion code table by table: what is erased, what only hides, what stays and why, what lives at the suppliers.
- **A choice may be thrown away.** Follow each checkbox from the screen to the database, for every way in (e-mail, social login, invite, store). Check that the answer is stored, that the sender reads it, and that a "yes" came from the owner of that address.

Done when every table, SDK, permission and external host has a row, or a word on why it holds no personal data.

## 3. Compare, both ways

- **Text to code:** take each sentence that states a fact, a time limit or a right, and mark it true, false or not proven. Include the promises outside the two texts, and the numbers.
- **Code to text:** take each row of the inventory and find the sentence that tells the person. None is a gap.

Then compare the texts with each other and across languages: the same rule in two places must say the same.

Done when every factual sentence has a verdict and every row has a sentence or a gap.

## 4. Go through the checklist

Read [references/checklist.md](references/checklist.md): the **Every app** part, plus only the parts the map calls for (web, mobile, game, minors, payment, AI, outside Brazil). Mark each item `ok`, `fix`, `decide` or `n/a`, with the evidence or the reason.

Laws and store rules change. Open the linked official page for each rule that supports a finding, and write the date you read it. When it cannot be opened, mark the item "to confirm" instead of quoting from memory.

Done when no item of those parts is left without a mark.

## 5. Deliver the report

Write it in the user's language, for someone who is neither a lawyer nor a developer: short sentences, each term explained once. Save two files outside the published site and give their paths: `report.md`, in the shape below, and `inventory.md`, with the map of step 1, the table of step 2 and the verdicts of steps 3 and 4.

```markdown
# <App>: revisão dos termos e da privacidade (<data>)

**Situação:** <uma frase: dá para publicar, ou o que impede>
**Comece por aqui:** <os 3 a 5 itens que mais pesam, uma linha cada>

## Checklist
### Antes de publicar
- [ ] **<O que fazer>** (texto | código | decisão). Hoje: <frase ou fato>. Prova: <arquivo:linha>. Regra: <link, lida em data>.
### Em seguida
### Antes de ligar <função planejada>
### Falta provar
- [ ] <a frase>: <o que provaria>
### Já está certo
### Não se aplica
- <parte ou item>: <motivo>

## Só o dono pode responder
1. <pergunta>. Sugestão: <...>, porque <...>.

## O que a revisão não garante
Nenhum advogado leu os textos. <os riscos que continuam, em linguagem simples>. <o que não deu para conferir>
```

- "Antes de publicar" takes only what harms or misleads the person about money, data or a right, breaks a license, or is missing where a law or a store requires it before the launch. The rest is "Em seguida", small errors of wording included. Order both by harm.
- An open item is one action in up to 60 words, besides Prova and Regra. Leave Regra out when no rule is behind it: a broken promise is enough. Small edits to the same text go together in one item, with the sentences listed.
- A decision is an item, and its question in the owner's list only points to it.
- When it is unclear whether a law covers the app, it is a decision, with the argument for each side, not `n/a`.

End by asking which items to do. Done when every `fix` and `decide` from step 4 and every false sentence or gap from step 3 is in the report once.

## 6. When asked to fix

- **The promise and the code go live together, or the code first.** When the app does less than the text says, choose with the owner: change the code or tell the truth in the text.
- Deleting data, changing a price or a refund, choosing a date, messaging people and publishing are the owner's calls: bring the proposal, with what cannot be undone.
- Write plainly: one idea per sentence, the person as "you", no clause that takes away a right the law gives.
- Every change of text raises its version and says what changed. Keep the proof of acceptance: version, date and language. An old acceptance is never invented. Give people who already use the app notice before the new text applies to them, and gather nearby changes in one version, so they get one notice.
- Test what now sustains a promise (the time limit at its exact edge, the refused choice, the deletion), then redo step 3 on the changed sentences, in every language.

Done when each approved item has its proof and the report shows what is still open and with whom.
