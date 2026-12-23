# Designing a skill

Read this in branch A, step 4, with the brief filled. It holds the decisions a draft gets wrong when nobody makes them.

## Where each piece goes

| Piece | Place |
|---|---|
| What every run needs, in order | `SKILL.md` |
| What only one branch needs, or a long table to look up | `references/`, linked from the step that needs it, with the condition for reading it |
| An operation that must come out the same every time, or a check code can decide | `scripts/`, with the command to run in the step |
| A template or file copied into the output | `assets/` |
| A fact the agent finds in one command | Nowhere: name the command |

One file is the default. Each extra file needs a row of this table as its reason.

## Where it can fail

Go through the steps and answer only the questions that apply:

- **A step depends on the one before.** What proves the earlier one worked, before going on?
- **A step changes something outside** (a publication, a database, another repo). What does the user approve first? If it stops halfway, what is already done, and how does the next run find out?
- **A service or tool may be missing.** How is that seen before the work starts, and is there another way or does it stop?
- **The skill repeats until the result is good.** What ends the loop, and after how many rounds does it go back to the user?
- **The same goal has several ways.** Which one is the default, and what makes the agent leave it?

Each answer becomes a line in the step it belongs to.

## The name

It has to say the task alone, because some agents show the model only the name: Codex CLI by default, and Claude Code for the skills used least when the list is full. Write the object and what is done to it, in the words the user would say: `release` becomes `release-notes`, and a name like `helper` says nothing. The repo's naming rules choose the order of the words.

## The description

The form is "Does X. Use when Y.": the result first, then one trigger per distinct case, in the words of the brief's "Asked with". Keep it under 300 characters: it is in the context of every session, used or not, and a long one gets cut or pushes others out. What the skill does inside, step by step, belongs in the body. Cut the text about how before a trigger, and run the trigger queries again after every cut.

When only the user ever calls the skill, set `disable-model-invocation: true` where the agent supports it: the description leaves the context.

| Before | After | Why |
|---|---|---|
| Helps with releases. | Writes the release notes from the merged PRs. Use when the user asks for a changelog or closes a version. | Names the result and the moment |
| Implements the invoice aggregation model. | Exports a month's invoices to the accountant's spreadsheet. Use when the user asks for the invoices of a month. | The user asks for the task, not for the model |
| Analyses data. | Finds what changed between two sales exports. Use when the user hands over two exports or asks why sales moved. | Says which data, so other data tasks stay out |

Add an exclusion ("Not for Z") only when the brief's "Stays out" names a skill or tool that shares the same words, and keep it if the trigger run shows it helps. Everywhere else it spends context in every session.
