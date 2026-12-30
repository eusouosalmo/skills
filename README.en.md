# eusouosalmo's skills

Skills that teach your AI agent (Claude Code, Codex, Cursor and others) to do three jobs well: build and protect a project's code with AI, produce short video from script to finished reel, and get a phone app ready for the stores.

Each skill was born from work I did by hand a few times, and is tested against the same agent without it: only what changes the result stays.

<p align="center">
  <img src="docs/media/reel-urna.gif" width="270" alt="Excerpt of a reel edited with these skills: split screen with an electronic voting machine animation timed to speech, and captions">
  <br>
  <sub>Excerpt of a reel made with these skills: script, cut, animation and captions.</sub>
</p>

[Leia em português](README.md)

## Get started in three steps

1. Install:

   ```bash
   npx skills@latest add eusouosalmo/skills
   ```

   The installer asks which skills to install and into which agents. Prefer the Claude Code plugin, which is versioned? See [other ways to install](#other-ways-to-install).

2. Going to use the reel skills? Run `/setup-eusouosalmo-skills` once. It finds your folders (reels, scripts, style, CapCut) and saves their paths, so no skill asks again.

3. Ask in plain words. The agent picks the skill from the request:

   - "write a reel script about Postgres indexes from these notes"
   - "cut the raw clips in this reel's folder and drop the bad takes"
   - "the agent forgot to run the tests again, turn this into a skill"

## Skills

### Short video, from script to post

In the order they enter a reel. All deliver their output in Portuguese.

1. [reel-script](skills/content/reel-script/SKILL.md) (beta): writes the script from your notes, with hook, one spoken CTA, timed teleprompter text and prints of its sources for the edit.
2. [reel-cut](skills/content/reel-cut/SKILL.md) (beta): joins the raw clips into a rough cut, picking the take to keep for each line and dropping backstage talk and long pauses, with a takes table approved before rendering.
3. [reel-motion](skills/content/reel-motion/SKILL.md) (beta): decides which stretches become animation, offers effects from a catalog (such as a giant word behind your head) and renders the scenes and overlays, timed to each spoken word.
4. [reel-finish](skills/content/reel-finish/SKILL.md) (beta): puts the finished reel together, as a CapCut project or as the final mp4 without CapCut, with captions, sounds, punch-ins and split screen in the style of one of your projects.
5. [post-caption](skills/content/post-caption/SKILL.md) (beta): writes the post caption for Instagram, TikTok, YouTube Shorts or LinkedIn, with one ask, source credit and hashtags within the platform's limits.

And the ones working around that sequence:

- [reel-edit](skills/content/reel-edit/SKILL.md) (beta): does the whole edit, from raw clips to finished reel, running reel-cut, reel-motion and reel-finish in order, with your approval between them, and picks up where it stopped in any session.
- [setup-eusouosalmo-skills](skills/content/setup-eusouosalmo-skills/SKILL.md) (beta): sets up the kit on a machine once, finding the folders and files the skills read.

### Engineering with AI

- [git-guardrails](skills/harness/git-guardrails/SKILL.md) (beta): installs, per project, a hook that stops the agent from running destructive git, with interactive and AFK profiles.

### Mobile apps

- [store-check](skills/mobile/store-check/SKILL.md) (beta): checks whether an app is ready for Google Play and the App Store, with proof for each rule, and says what is missing and who fixes it. [Its limits](skills/mobile/README.md) (in Portuguese).

```bash
npx skills@latest add eusouosalmo/skills --skill store-check
```

**Status:** `beta` and `stable` are installed by both paths. `draft` is still being tested and stays in the repo, to read or copy:

- [skill-builder](skills/harness/skill-builder/SKILL.md) (draft): creates a skill from real work, designing it with you before writing, and improves it from the corrections made in use, with evals that grow until promotion.
- [skill-check](skills/harness/skill-check/SKILL.md) (draft): checks a skill of yours before you publish it, or someone else's before you install or copy it, scores it and says what to fix with file and line.
- [worktree-ready](skills/harness/worktree-ready/SKILL.md) (draft): makes a project's git worktrees come up isolated (own database, ports and session) and go away clean, by installing setup, check and teardown scripts the team owns.
- [study-plan](skills/study/study-plan/SKILL.md) (draft): builds a study workbook for an exam, course, skill or project, with blocks that fit the time, focused material for each topic, spaced reviews and a clear way back after a delay.

## Why these skills

Generating code got cheap. What still sets software apart is the engineering around it: architecture, tests, and the harness that keeps an agent on track. Content is the same: an agent writes a script in seconds, but it comes out generic, with unsourced facts and a weak hook.

A skill here is what I learned correcting the agent, written so it does not make the same mistake again. They are small and composable: read them, fork them, adapt them to your stack and your voice.

I share how I build with AI on [Instagram](https://www.instagram.com/eusouosalmo/), [YouTube](https://www.youtube.com/@eusouosalmo) and at [eusouosalmo.dev](https://eusouosalmo.dev).

## Other ways to install

Two ways in. Pick one: installing the same skill both ways loads it twice, once as `<name>` and once as `eusouosalmo-skills:<name>`.

<details>
<summary>npx skills, for any agent (not versioned)</summary>

Installs and updates from the latest commit on `main`. For a single skill, add `--skill <name>`. To update or remove:

```bash
npx skills@latest update
npx skills@latest remove <name>
```

</details>

<details>
<summary>Claude Code plugin (versioned)</summary>

You stay on a release until you update. Each release and its changelog are on the [Releases](https://github.com/eusouosalmo/skills/releases) page.

```bash
claude plugin marketplace add eusouosalmo/skills
claude plugin install eusouosalmo-skills@eusouosalmo
```

Skills show up as `eusouosalmo-skills:<name>`. Pick one channel: with both the plugin and `npx skills`, every skill shows up twice.

Auto-update is off by default for marketplaces that are not Anthropic's. To get new versions without doing anything, turn it on for `eusouosalmo` under `/plugin`, Marketplaces. Or update by hand, the marketplace and then the plugin:

```bash
claude plugin marketplace update eusouosalmo
claude plugin update eusouosalmo-skills@eusouosalmo
```

To remove the plugin, or the marketplace together with its plugin:

```bash
claude plugin uninstall eusouosalmo-skills@eusouosalmo
claude plugin marketplace remove eusouosalmo
```

</details>

## How this repo works

Every skill follows the [Agent Skills specification](https://agentskills.io/specification). Skill instructions are written in English; content skills deliver their output in Portuguese. Conventions (naming, maturity, language) are in [AGENTS.md](AGENTS.md) and the reasons behind them in [docs/adr](docs/adr). The structure owes a lot to [Matt Pocock's skills](https://github.com/mattpocock/skills).

## License

[MIT](LICENSE)
