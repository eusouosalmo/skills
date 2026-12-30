# Changelog

## [0.12.0](https://github.com/eusouosalmo/skills/compare/v0.11.0...v0.12.0) (2026-12-30)


### Features

* **store-check:** check a mobile app against the rules of the stores, with proof ([d36880c](https://github.com/eusouosalmo/skills/commit/d36880c67eb2553f50f0f4463a45c7b9061f6817))
* **store-check:** check a mobile app against the rules of the stores, with proof ([0706c1a](https://github.com/eusouosalmo/skills/commit/0706c1a3d01988272e3995ec5e00c3e2c08d0eb7))

## [0.11.0](https://github.com/eusouosalmo/skills/compare/v0.10.0...v0.11.0) (2026-12-29)


### Features

* **study:** add study-plan, a workbook for learning anything ([#136](https://github.com/eusouosalmo/skills/issues/136)) ([6ba3a98](https://github.com/eusouosalmo/skills/commit/6ba3a98668d6119f4d686121b2e7e6734d341ff4))

## [0.10.0](https://github.com/eusouosalmo/skills/compare/v0.9.0...v0.10.0) (2026-12-23)


### Features

* **harness:** teach names that stand alone and short descriptions ([#134](https://github.com/eusouosalmo/skills/issues/134)) ([4af3a43](https://github.com/eusouosalmo/skills/commit/4af3a43dbf40d2c176b7b054fb0fffb465ebaec7))

## [0.9.0](https://github.com/eusouosalmo/skills/compare/v0.8.0...v0.9.0) (2026-12-23)


### ⚠ BREAKING CHANGES

* **harness:** skill-forge leaves the plugin. Its successor, skill-builder, is a draft until it is promoted.

### Features

* **harness:** replace skill-forge with skill-builder and skill-check ([#133](https://github.com/eusouosalmo/skills/issues/133)) ([0971436](https://github.com/eusouosalmo/skills/commit/0971436129f0d27a5e913fbed50ab23e34855231))
* **worktree-ready:** add a draft skill that isolates a project's worktrees ([f7979a2](https://github.com/eusouosalmo/skills/commit/f7979a2048d75023f4f166ffb8bc9221c41ff5cb))
* **worktree-ready:** add a draft skill that isolates a project's worktrees ([21ac94d](https://github.com/eusouosalmo/skills/commit/21ac94d539f9ca1192d39fcc0bf0fe4de40de75c))


### Bug Fixes

* **worktree-ready:** drop a template _wip with either marker and count only self-recorded slots ([#128](https://github.com/eusouosalmo/skills/issues/128)) ([61a312c](https://github.com/eusouosalmo/skills/commit/61a312cb939de1fc8f1695d13000b2608b8cefa4))
* **worktree-ready:** flag a database host port another project may take ([#131](https://github.com/eusouosalmo/skills/issues/131)) ([e2bcc0e](https://github.com/eusouosalmo/skills/commit/e2bcc0ed5aba067f074e156d83fc79db0e7f3df7))
* **worktree-ready:** match _wip leftovers by exact name, take live ids from folders, widen detect ([#129](https://github.com/eusouosalmo/skills/issues/129)) ([4520c8d](https://github.com/eusouosalmo/skills/commit/4520c8dded86732736ab53ad3a62813aa11b42be))

## [0.8.0](https://github.com/eusouosalmo/skills/compare/v0.7.0...v0.8.0) (2026-11-28)


### ⚠ BREAKING CHANGES

* the voice skill is no longer installed by npx skills or the Claude Code plugin. post-caption and reel-script still work without it and mark spoken lines as provisional.

### Features

* **reel-edit:** write edicao.md only through a CLI so stops resume from any entry ([#119](https://github.com/eusouosalmo/skills/issues/119)) ([9d6f3c3](https://github.com/eusouosalmo/skills/commit/9d6f3c344813b2c4ef3d893f3a114f94c8be0fd0))
* **reel-finish:** put overlays marked behind under the cut-out of the person ([d9a955e](https://github.com/eusouosalmo/skills/commit/d9a955e5c7d6001edf56260a45fd395c358bd091))
* **reel-motion:** offer named effects from a catalog at the plan gate ([49ff724](https://github.com/eusouosalmo/skills/commit/49ff72449b3818b913822731c69a19e5da644374))
* remove eusouosalmo-voice from the public kit ([63bc724](https://github.com/eusouosalmo/skills/commit/63bc72439727a21d094d715f7b3a8fae0a0b13bf))
* **skill-forge:** start skills as drafts and harden them in use ([a56e0ea](https://github.com/eusouosalmo/skills/commit/a56e0ea7a62ca4b9e9d86c85f44b553bb9b220ec))


### Bug Fixes

* **reel-finish:** read the words colour from the reference text effect ([8cbe5ab](https://github.com/eusouosalmo/skills/commit/8cbe5abe68bad4c708f742a513f64ac2f464e4b5))
* **reel-motion:** use the design system highlighter colour in source shots ([d60624e](https://github.com/eusouosalmo/skills/commit/d60624e1347b384e57d5fb2b8dd16dab0c04081d))

## [0.7.0](https://github.com/eusouosalmo/skills/compare/v0.6.0...v0.7.0) (2026-11-02)


### Features

* promote all draft skills to beta ([58eea5c](https://github.com/eusouosalmo/skills/commit/58eea5c8d492c806b8df80a7eb5c942df63ebf8c))

## [0.6.0](https://github.com/eusouosalmo/skills/compare/v0.5.0...v0.6.0) (2026-10-27)


### ⚠ BREAKING CHANGES

* skills renamed: writing-short-video-scripts to reel-script, cutting-raw-takes to reel-cut, animating-reel-scenes to reel-motion, finishing-reels to reel-finish, editing-reels to reel-edit, writing-post-captions to post-caption, writing-as-eusouosalmo to eusouosalmo-voice, creating-skills to skill-forge, setting-up-git-guardrails to git-guardrails. Reinstall to get the new names; npx skills leaves the old folders behind.

### Features

* **content:** estimate script duration at the author's measured speaking rate ([5a2e248](https://github.com/eusouosalmo/skills/commit/5a2e248670890d7bcd2ecd240a9160efa09432ad))
* **content:** hybrid screen mode in reel-motion ([9dbd050](https://github.com/eusouosalmo/skills/commit/9dbd050dc5dadab55089596efad2814599a26836))
* rename every skill to a short, theme-first name ([8b5b419](https://github.com/eusouosalmo/skills/commit/8b5b4194486a999df4bcdf6d8874ceda345234ec))


### Bug Fixes

* **content:** upper-case CapCut captions so accented letters stay capital ([49a88e9](https://github.com/eusouosalmo/skills/commit/49a88e930ab93235b906925c7919caafa385c980))

## [0.5.0](https://github.com/eusouosalmo/skills/compare/v0.4.0...v0.5.0) (2026-10-27)


### Features

* **content:** add assembling-capcut-projects skill in draft ([aa814cb](https://github.com/eusouosalmo/skills/commit/aa814cb6ff619097456b34ca03e319f7c49d6c19))
* **content:** add editing-reels skill in draft ([d0dd7eb](https://github.com/eusouosalmo/skills/commit/d0dd7eb2b2853cfbe97b26227440816aacfe72a0))
* **content:** add punch-ins with their sound to finishing-reels ([f267bb8](https://github.com/eusouosalmo/skills/commit/f267bb8cce1e20f12a6bdd32b183fbd8ee223532))
* **content:** add setting-up-reel-skills in draft ([9fc228b](https://github.com/eusouosalmo/skills/commit/9fc228bc29f3be2172244bf0c759583265a98307))
* **content:** add words on screen behind the head to finishing-reels ([c83c41c](https://github.com/eusouosalmo/skills/commit/c83c41ccedeb02e49a473b4187cd8111f58dfd5d))
* **content:** caption height per range in finishing-reels ([f9e4262](https://github.com/eusouosalmo/skills/commit/f9e4262727909beae560990976a57537f884359a))
* **content:** capture source prints in writing-short-video-scripts ([5d81b9f](https://github.com/eusouosalmo/skills/commit/5d81b9f4549e3716637f21eed4fdf09b55865f6c))
* **content:** finish reels as a final mp4 and rename to finishing-reels ([2222e71](https://github.com/eusouosalmo/skills/commit/2222e71ce89b16bbdc36df0bd249d71285640615))
* **content:** promote setting-up-reel-skills to beta ([b997304](https://github.com/eusouosalmo/skills/commit/b99730421e4c78be0677f2b3d5e5464adc19beae))
* **content:** render the final mp4 without the CapCut cache ([c873c2f](https://github.com/eusouosalmo/skills/commit/c873c2f0deeacbb0693f2f3ec23bfaa3a517e577))
* **content:** turn the reel setup into setup-eusouosalmo-skills ([340fd73](https://github.com/eusouosalmo/skills/commit/340fd730b788e8163ce7a367c8249b303bdd22af))


### Bug Fixes

* **content:** keep split-screen panels inside the side and top safe margins in animating-reel-scenes ([89cc3b1](https://github.com/eusouosalmo/skills/commit/89cc3b15e11c1d7e3445090940d1f08f9b03396b))
* **content:** refuse to save a print of an error page in capture_source ([7e5fcf8](https://github.com/eusouosalmo/skills/commit/7e5fcf809bd65861a73f9fbbd61d516f809daca6))
* **content:** widen the top-right safe band to 250 px in animating-reel-scenes ([cc183a0](https://github.com/eusouosalmo/skills/commit/cc183a03f1bfa9a3409e022c2843679e36f8b60c))

## [0.4.0](https://github.com/eusouosalmo/skills/compare/v0.3.0...v0.4.0) (2026-10-16)


### Features

* **content:** add cutting-raw-takes draft skill for rough cuts of raw takes ([a19f89d](https://github.com/eusouosalmo/skills/commit/a19f89d28aab4b4a77995184d7440af17282e492))
* **content:** detect reading takes, breaths and restarts in cutting-raw-takes ([3c79224](https://github.com/eusouosalmo/skills/commit/3c79224f6f5a458abe06818b8dc89bd0844ec699))
* **content:** material sound effects and a motion audit in animating-reel-scenes ([bde286b](https://github.com/eusouosalmo/skills/commit/bde286b13c317e2c0f1eb150d9d52ff100c0fe50))
* **content:** promote cutting-raw-takes to beta ([f30e653](https://github.com/eusouosalmo/skills/commit/f30e6532cb553e99ef3987f97164a9f40be0797d))
* **content:** twelve more synthesised sound effects in animating-reel-scenes ([7e4ffa7](https://github.com/eusouosalmo/skills/commit/7e4ffa74563b1a39e695d47953eb2f9b60179a93))


### Bug Fixes

* **content:** cap parallel renders at two in animating-reel-scenes ([f7f9b32](https://github.com/eusouosalmo/skills/commit/f7f9b322542d4f793ddd977ef8583c5abedd15a8))
* **content:** frame solid-background images as stickers in animating-reel-scenes ([1cb8e4b](https://github.com/eusouosalmo/skills/commit/1cb8e4beb775cd948f7cd58cadc1378302f548b4))

## [0.3.0](https://github.com/eusouosalmo/skills/compare/v0.2.0...v0.3.0) (2026-10-13)


### Features

* **content:** image passage and return to the analogy in writing-short-video-scripts ([4f48999](https://github.com/eusouosalmo/skills/commit/4f48999820c5b785e4a019e5561de440ffdbcac3))
* **content:** ladder test and case as opener in writing-short-video-scripts ([1b3052c](https://github.com/eusouosalmo/skills/commit/1b3052c89876ab60b11d358007c0dc662a9a59af))
* **content:** new hook patterns and terms rule in writing-short-video-scripts ([906a916](https://github.com/eusouosalmo/skills/commit/906a9167611820ae8c1f7e7f1dd03a57dbe59396))
* **content:** promote writing-short-video-scripts to beta ([dd6b4b6](https://github.com/eusouosalmo/skills/commit/dd6b4b6a488150a5a67e231e6d1a4af8a1617f95))
* **content:** research facts before writing in writing-short-video-scripts ([311737e](https://github.com/eusouosalmo/skills/commit/311737e2afb44b85280cffef91846fdd9c0ee3c6))
* **content:** visual hook form instead of repeated hook text in writing-short-video-scripts ([7d8c4bb](https://github.com/eusouosalmo/skills/commit/7d8c4bb4900f26b47225a15368ab3743f7867665))


### Bug Fixes

* **content:** ask for a stage-scale change where only small ones happen in animating-reel-scenes ([c207b61](https://github.com/eusouosalmo/skills/commit/c207b6173c496958240480b85b3f5d5ba29d6af4))
* **content:** count rhythm in beats and trace pointed places in animating-reel-scenes ([f74cd39](https://github.com/eusouosalmo/skills/commit/f74cd39e9350f61cd26c604e76816de6fd1bfe50))

## [0.2.0](https://github.com/eusouosalmo/skills/compare/v0.1.0...v0.2.0) (2026-10-12)


### Features

* **content:** breakdown, choreography and impact screen in animating-reel-scenes ([8d7b28c](https://github.com/eusouosalmo/skills/commit/8d7b28c8b14802c75b90ee1d26cd6763194f2ef1))
* **content:** replace the fixed spine with a format menu in writing-short-video-scripts ([05cb921](https://github.com/eusouosalmo/skills/commit/05cb921455f73d69299ab580424c8a7389df4393))

## 0.1.0 (2026-10-08)


### Features

* **content:** a sound for every motion event in animating-reel-scenes ([8c33c1a](https://github.com/eusouosalmo/skills/commit/8c33c1a2b24cb14180b48fa2930be77bb0b6e344))
* **content:** add animating-reel-scenes skill (draft) ([4420634](https://github.com/eusouosalmo/skills/commit/4420634c87ca27ce846b9341828aecb447c4def5))
* **content:** add setup check and sharpen asset rules in animating-reel-scenes ([ca3c0b3](https://github.com/eusouosalmo/skills/commit/ca3c0b3670f6a72ade1825b42bb51407991d37ce))
* **content:** add writing-as-eusouosalmo skill (draft) ([8df1c53](https://github.com/eusouosalmo/skills/commit/8df1c53e0235dc568b845f49a05929638927b524))
* **content:** add writing-post-captions skill (draft) ([7506cb5](https://github.com/eusouosalmo/skills/commit/7506cb5034acebf17763e8e013b827176d26d497))
* **content:** add writing-short-video-scripts skill (draft) ([499f612](https://github.com/eusouosalmo/skills/commit/499f61233469cec5775eda8239f580d96f1eaf1e))
* **content:** ask for concrete examples and keep the user's words in writing-as-eusouosalmo ([93c32d5](https://github.com/eusouosalmo/skills/commit/93c32d5e3c5f877256fccf7bf3a7b76cb36dd008))
* **content:** centre the drawing in the split-screen top panel in animating-reel-scenes ([0eaa41e](https://github.com/eusouosalmo/skills/commit/0eaa41e1277f0cd1c79578befbbb661681f17cb9))
* **content:** deliver split screens as a transparent top panel in animating-reel-scenes ([d057bef](https://github.com/eusouosalmo/skills/commit/d057bef4c8c157673b388477e07b7a82c552c817))
* **content:** keep each reel in a fixed folder layout in animating-reel-scenes ([21b4c18](https://github.com/eusouosalmo/skills/commit/21b4c18e8af2ab1e712032795049d1f028594cb9))
* **content:** keep the author's story undated, faithful and fluent in writing-as-eusouosalmo ([09050c8](https://github.com/eusouosalmo/skills/commit/09050c8851e7c3ac17a75b16c7bfeb70190ed4ad))
* **content:** promote animating-reel-scenes to beta ([181bf01](https://github.com/eusouosalmo/skills/commit/181bf013343ba3951538f5006baeb7dd6008e392))
* **content:** time words with Whisper and add split screen, source shot and sound in animating-reel-scenes ([d73fcb5](https://github.com/eusouosalmo/skills/commit/d73fcb57284c4f9d9c57fe227ce2153ca9629d54))
* **harness:** add creating-skills skill (draft) ([5f36acb](https://github.com/eusouosalmo/skills/commit/5f36acb7d07c970a6a134adc4dd8beb57b0252eb))
* **harness:** add setting-up-git-guardrails skill (draft) ([7f75f64](https://github.com/eusouosalmo/skills/commit/7f75f6409de60883702cc2da9de1245ffc001414))
* **harness:** ground each verdict rule and fix ask-and-stop evals in creating-skills ([1589d9c](https://github.com/eusouosalmo/skills/commit/1589d9c425ba7fc1bf96ebcbbd9c985f4beb4fdf))
* **harness:** promote creating-skills to beta ([4a2077d](https://github.com/eusouosalmo/skills/commit/4a2077d13c9ca7ef1cb55f4e298002ba08fb827e))
* install the repo as a versioned Claude Code plugin ([7abe3d7](https://github.com/eusouosalmo/skills/commit/7abe3d722200bd14b8f296f3194fc31cb38dd155))


### Bug Fixes

* **content:** ask only for summarised specifics in writing-short-video-scripts ([033d245](https://github.com/eusouosalmo/skills/commit/033d245ccedb122786f6b62d9c2ac155181d6932))
