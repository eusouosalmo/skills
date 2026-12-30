# Google Play

Pages read on **2026-12-29**. `H/123` is `https://support.google.com/googleplay/android-developer/answer/123`, and `D/x` is `https://developer.android.com/x`. **moves**: open the page again, whatever the date.

## Contents

- [Build](#build) | [Permissions](#permissions) | [Test and access](#test-and-access) | [Forms](#forms) | [Privacy](#privacy) | [Children](#children) | [Accounts, users, AI](#accounts-users-ai) | [Money](#money) | [Store page](#store-page) | [Quality](#quality)

## Build

| Rule | How to check, and the proof that counts | Page |
|---|---|---|
| Targets the API level in force: 36 for new apps and updates. **moves** each year | `targetSdkVersion` in the bundle, not in the Gradle file | H/11926878 |
| Has 64-bit libraries | each `armeabi-v7a` library has its `arm64-v8a` one, or there is no native code | D/google/play/requirements/64-bit |
| 16 KB memory pages, when targeting 35 or more. Updates are blocked from 2027-02-01. **moves** | every 64-bit `.so`: `LOAD` alignment of `0x4000` or more. Check the bundle: a plugin may bring an old library | D/guide/practices/page-sizes |
| App bundle, Play App Signing, signed with the upload key | signature in the bundle; who holds the key, and its backup (ask, never open it) | H/9859152 |
| Not debuggable, no debug screens or hidden gestures | `debuggable` off; read what guards each debug screen. "Hidden, dormant, or undocumented features" are refused | https://play.google/developer-content-policy/ |
| Version code never used before | ask, or the release history | H/9859152 |
| Size: base 500 MB; a notice appears over 200 MB on mobile data | size of the bundle, as an upper bound | H/9859372 |
| Symbols for native crashes and the R8 map: recommended | `BUNDLE-METADATA` in the bundle | H/9848633 |

## Permissions

Take them from the **merged** manifest (the build). Each needs a feature that the person can see. Ask in context, and work without it when refused.

| If the build has | Then | Page |
|---|---|---|
| `READ_MEDIA_IMAGES`, `READ_MEDIA_VIDEO` | the photo picker instead, unless broad access is the app's core; then a declaration | H/14115180 |
| `ACCESS_BACKGROUND_LOCATION` | declaration and video; must be core to the app | H/9799150 |
| any `FOREGROUND_SERVICE_*`, or full-screen intent | a declaration for each type, with a description and a video | H/13392821 |
| `SCHEDULE_EXACT_ALARM`, `USE_EXACT_ALARM` | the first is off by default since Android 14: check, ask and go on without it. The second is for alarm and calendar apps | D/about/versions/14/changes/schedule-exact-alarms, H/9888170 |
| `android.permission.health.*` (Health Connect) | the Health declaration with each data type and its use, and a privacy policy that covers it | H/14738291, H/9888170 |
| SMS or call log; all files; `QUERY_ALL_PACKAGES`; accessibility; install packages; VPN | allowed for few uses, with a declaration: read the page before anything else | H/10208820, H/10467955, H/10158779, H/9888170 |
| `AD_ID` | the advertising ID form says yes, and why; forbidden to send for children | H/6048248 |
| one that nobody uses (often from a plugin) | take it out with `tools:node="remove"` | H/9888170 |

## Test and access

| Rule | How to check | Page |
|---|---|---|
| Personal account created after 2023-11-13: a **closed** test with 12 people opted in for the last 14 days in a row, before asking for production. **moves** | ask the account's type and date; count who is still in | H/14151465 |
| Developer identity and package name verified, in force in Brazil, Indonesia, Singapore and Thailand. **moves** | the notice in the console: the person | D/developer-verification |
| New personal accounts show that they have a real Android device, in the Play Console app, before the app is public | the task in the console: the person | H/14316361 |
| The closed test opens only with the setup done: forms, category, contact and store page with its pictures | the sections below | H/14151465, H/9859454 |
| Who is in the internal test does not get the closed one until they leave it | ask who is in both | H/9845334 |
| The request for production asks how testers were found, what they used and said, and what changed | keep the feedback from the first day | H/14151465 |

## Forms

All in App content. "Nothing" is also an answer: most are asked of every app.

| Form | Proof for the answer | Page |
|---|---|---|
| Privacy policy, ads, sign-in details (these three come before the audience) | the live link; ad libraries; what is behind a login or a payment | H/9859455 |
| Target audience | who it was **designed** for. Any band under 13 brings [Children](#children) | H/9867159 |
| Content rating | texts, pictures, users' content, purchases. Again when one of them changes. The questions show only in the console | H/9859655 |
| Data safety, even with nothing collected; needed from the closed test on | *collect* is to send off the device, **libraries included**. Compare three things: the code, the form, the policy | H/10787469 |
| Health, financial, government, news | the features; "none" is a valid answer | H/14738291, H/13849271, H/9514050, H/16189314 |
| Trader status, for every account, by 2027-02-01. **moves** | who sells as a business. Outside the EEA and the UK, one may declare as a non-trader | H/17594752 |

**Seen in the console on 2026-12-29**, filling in a new app. No page was found that says it, so look again:

- **The order counts.** Privacy policy, ads, sign-in details, then content rating, then target audience, then data safety. Without a rating, the console refuses bands under 13. Without an audience, data safety is saved only as a draft.
- **Three answers are the person's**, so ask before you tick them: the terms of the rating body (IARC), before its questionnaire; with a band under 13, a confirmation that the app and its libraries obey *all* laws that protect children; and, as the last step of the store page, whether pictures made or edited with AI are labelled (H/17262077 does not define what counts). Say which doubts are open.
- **The contact e-mail and site are public as soon as they are saved**, with no review. The other forms wait in the publishing overview until the person sends them.

## Privacy

| Rule | How to check | Page |
|---|---|---|
| A policy at a public link: no PDF, no region lock, valid HTTPS | open it signed out | H/10144311 |
| A link or the text **inside the app** too, even with no data | find the button and its address | H/10144311 |
| It names the app or the developer as in the store, a contact, what is collected and who gets it, how it is protected, for how long, and how to erase it | read it beside the facts of step 2; each library that sends data must be there | H/10144311 |
| Sensitive data that people would not expect: a notice in the app and consent, before | the order of the screens and calls | H/10144311 |

## Children

When any declared band is under 13. Google may also decide by the pictures and words.

| Rule | How to check | Page |
|---|---|---|
| No advertising or device identifiers from children or unknown ages | permissions and each library | H/9893335 |
| Every library is approved for children, is behind a neutral age question, or collects nothing from them | each library's own terms | H/9893335 |
| No API whose terms forbid apps for children. Outside this policy, the same clause in a service that only made the voices or pictures binds you by contract | the terms, step 5 of the skill | H/9893335 |
| The age said on the site, in the store text and in the form is the same | compare them | H/9893335 |
| Ads only from networks of the Families programme | the ad library | H/9893335 |
| Google asks for no parental gate before links or purchases; Apple does in the Kids category | do not report it as missing here | H/9893335 |
| Not declared for children, but the page looks like it is | icon, pictures and words of the listing | H/9867159 |

## Accounts, users, AI

| If the app has | Then | Page |
|---|---|---|
| accounts created in the app **or on a page it opens** | a path in the app to delete the account and its data, **and** a web link for it, given in Data safety | H/13327111 |
| content from users | terms, moderation, report content and people, block people | H/9876937 |
| AI that generates in the app | a way to report what it made. Content made beforehand: the pages ask for no declaration | H/13985936, H/14094294 |
| health or medical features, wellness included | say in the store text that it is not a medical device and send people to a professional, or give proof of approval | H/16679511 |
| a login | test credentials that stay valid, with steps for codes | H/9859455 |

## Money

| Rule | How to check | Page |
|---|---|---|
| Digital goods through Google's billing, with no push to pay elsewhere; the exceptions are by country. **moves** | the purchase flow, the links, the site they open | H/9858738 |
| A billing library still accepted: 8 until 2027-08-31, then 9. **moves** | the version in the lock file | D/google/play/billing/deprecation-faq |
| Subscriptions: price, period, renewal and how to cancel, clear before paying | the offer screen | H/9900533 |
| The store page says that something is paid | the text | H/9858738 |
| Donations and tips: allowed outside Google's billing only in some cases | the links and buttons, and what is given in return | H/9858738, H/10281818 |
| Selling shows the full address of a personal account | tell the person before they sell | H/13628312 |

## Store page

| Rule | Page |
|---|---|
| Name 30, short text 80, full text 4,000 characters | H/9859152 |
| No "best", "free", "new", rankings, emoji or capitals in the name and icon; no invented praise, no repeated keywords | H/9898842 |
| Icon 512 x 512, 32-bit PNG, up to 1 MB. Feature graphic 1024 x 500, no transparency, required | H/9866151 |
| 2 to 8 screenshots of the real app, no transparency, the long side at most 2.3 times the short one | H/9866151 |
| Category, contact e-mail. A personal account shows the legal name and country | H/9859673, H/13628312 |

## Quality

| Rule | How to check | Page |
|---|---|---|
| Enough to do, no crash, no dead end or "coming soon" | walk through the screens | https://play.google/developer-content-policy/ |
| Android 16, at target 36: draws to the edges, the back gesture, large screens (games are exempt) | on a device, or `unknown` | D/about/versions/16/behavior-changes-16 |
| Memory limits, and code optimised when it is large (games: over 50 MB of DEX), from 2027-02-15. **moves** | measured on a phone, or `unknown` | H/18852573 |
| Rights to the name, pictures, sounds and brands | step 5 of the skill | https://play.google/developer-content-policy/ |

Deadlines: D/distribute/play-policies and H/19029379.
