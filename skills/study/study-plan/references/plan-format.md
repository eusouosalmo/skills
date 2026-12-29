# plan.json

The file `scripts/study_plan.py` reads. Keys in English, contents in the student's language. Dates are `YYYY-MM-DD`.

```json
{
  "title": "Plano de estudo: violão",
  "goal": "Tocar três músicas inteiras, sem parar, até 20/03/2027.",
  "start": "2027-01-11",
  "deadline": "2027-03-20",
  "block_minutes": 45,
  "split": [18, 18, 9],
  "min_score": 7,
  "review_days": [1, 7, 21],
  "final_days": 7,
  "week": {
    "mon": ["Revisão", "Acordes"],
    "wed": ["Revisão", "Ritmo"],
    "fri": ["Acordes", "Tocar uma música", "Recuperação"]
  },
  "short_day": ["Revisão", "Acordes"],
  "special_blocks": [
    {"name": "Tocar uma música", "do": "Toque a música da vez do começo ao fim e grave no celular.",
     "link": {"title": "Cifra da música 1", "url": "https://..."}}
  ],
  "dates": [
    {"date": "2027-02-08", "what": "Carnaval", "kind": "off"},
    {"date": "2027-02-19", "what": "Ensaio geral no lugar do plano do dia", "kind": "replace"}
  ],
  "subjects": [
    {"name": "Acordes", "topics": [
      {"name": "Troca entre Dó e Sol", "parts": [
        {"name": "posição dos dedos",
         "do": "Veja o trecho e monte os dois acordes devagar. Depois troque de um para o outro com metrônomo.",
         "video": {"title": "...", "url": "https://...", "where": "de 1:20 a 9:00", "minutes": 8, "checked": "2026-12-29"},
         "practice": {"title": "Troca com metrônomo", "no_url": "exercício próprio", "where": "60 bpm, 3 vezes sem parar"}}
      ]},
      {"name": "Pestana", "reserve": 1, "parts": [{"do": "..."}]}
    ]}
  ],
  "exam": null,
  "deliverables": [
    {"name": "Música 1 inteira", "due": "2027-02-06", "done_when": "Gravação do começo ao fim, sem parar, no andamento da cifra."}
  ],
  "notes": [{"title": "Afinador", "text": "Qualquer aplicativo gratuito de afinador serve."}]
}
```

## Fields

- `deadline`: the day of the exam or delivery; no study on it. When the last day is a study day, use the day after. `null` for a goal without a date.
- `block_minutes`, `split`: the three numbers (learn, practise, correct) add up to the block. Default 60 and 25, 25, 10.
- `review_days`: days from one review to the next. Up to 3 with a deadline, because the 4th review falls in the last `final_days`; up to 4 without one. Defaults: 1, 7, 30 with a deadline and 1, 7, 21, 60 without. For a deadline within a month, 1 and 7 are enough.
- `week`: the slots of each day, in order. A slot holds the name of a subject, of a special block, `Revisão` or `Recuperação` (spelled exactly like this).
- `warmup_minutes`: review time at the start of the day, for plans with one block a day. It replaces the `Revisão` slot and is not part of `block_minutes`. Default 0.
- `recovery_extra`: what `Recuperação` does when nothing is late: `reserve` (default) brings the Reserve in, `ahead` moves to the next planned block and leaves the Reserve for the end. Use `ahead` when topics depend on each other.
- `practice_kind`: `recall` (default) for questions and content, `doing` for an instrument, a language spoken, a craft or code. It changes how the workbook explains practice, score and review.
- `special_blocks`: slots that are not a queue of topics: mixed practice, an open project block, conversation. Up to 8.
- `dates`: `off` is a free day, `replace` puts `what` in place of the day's plan (a mock exam), `note` only shows a reminder. Deliverables and the deadline get in by themselves.
- `subjects[].slot`: name of the queue, when several subjects share one in sequence. Give the same `slot` to each and use that name in `week`. Default: the subject's own name.
- `subjects[].topics[].reserve`: order of entry in the Reserve: 1, 2, 3 across the whole plan. Leave it out for the main plan.
- `subjects[].topics[].review`: how to review this topic in 5 to 10 minutes ("Desenhe de memória o caminho da issue ao PR e compare com o doc"). Hoje shows it in the review list. Worth writing when the practice itself is too long to repeat. No final full stop.
- `parts[]`: one per block. `name` only when the topic has more than one part. `do` has up to 240 characters. `video` or `reading` is required, except in a part marked `"only_practice": true` (recording, performing), and `practice` always is.
- Material: `title`, `url`, `where` (the exact stretch; for a practice, which questions or the criterion that shows it is done), `minutes` (of the stretch, for video and reading), `checked` (the day you opened it). With no address, `no_url` says what it is: a book, a class, an own exercise. `unverified` says what you could not confirm about a link ("abri a página da aula, não o vídeo").
- `exam`: `{"sections": [{"name", "questions", "weight"}], "papers": [{"title", "url", "answers_url"}]}` creates the tab Simulados, with the score by weight. Without an exam, `deliverables` creates the tab Entregas. One of the two is required.
- `short_day`: what to do first when there is little time, in the student's words.
- `notes`: extra lines at the end of Como usar: a site that asks for an account, a gap in the material.

## Tabs

- **Hoje**: the day's blocks, the top of the review list, up to 6 late blocks, progress. All formulas.
- **Como usar**: written by the script from the plan, so it always matches the rules.
- **Assuntos**: one row per block, grouped by subject. The student types only in the yellow cells: date done, score, review dates.
- **Erros**, **Simulados** or **Entregas**: typed by the student.
- **Ajustes**: dates, review intervals, pass mark, the week. `B11` shows the workbook as if it were another day.

## How the rows move

- A subject's slot shows its next block without a date. Nothing is skipped after a missed day.
- A block is late when its planned day has passed. `Recuperação` shows the oldest late block that is not already in the day's plan; after the late ones, what `recovery_extra` says.
- A Reserve topic also enters when its queue has nothing else left, and never counts as late.
- A topic enters review when all its parts have a date. A score below the pass mark turns it into `Refazer`, first in the list, until the score is replaced.

## Testing by hand

Without LibreOffice, open the workbook in the target app, set `Ajustes!B11` and check: the first study day; the day after, with day 1 dated; a recovery day with nothing done; a topic with a score of 4; the last recovery day with everything done. Clear `B11` and every date you typed.
