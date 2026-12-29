# App Store

Pages read on **2026-12-29**. `G 2.1` is a section of the [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) (last updated 2026-10-16), and `A/x` is `https://developer.apple.com/x`. **moves**: open the page again, whatever the date.

## Contents

- [Build](#build) | [Complete and honest](#complete-and-honest) | [Privacy](#privacy) | [Accounts and users](#accounts-and-users) | [Money](#money) | [Children](#children) | [Store page and account](#store-page-and-account)

## Build

| Rule | How to check, and the proof that counts | Page |
|---|---|---|
| Built with Xcode 26 and the iOS 26 SDK or later; iOS 27 SDK from April 2027. **moves** | `DTXcode` and `DTSDKName` in `Info.plist` | A/news/upcoming-requirements/, A/app-store/submitting/ |
| Release build, distribution profile, no debug library or screen | the profile and the frameworks in the `.ipa`; what guards each debug screen | G 2.1, 2.5.19 |
| A purpose text for each protected thing used, saying clearly what for, and **none empty** | `NS...UsageDescription` in `Info.plist`, beside the code. Engines and plugins leave empty or generic ones | G 5.1.1 |
| Entitlements and capabilities match what is used (HealthKit, push, sign-in) | the `.entitlements` file, beside the code | G 2.5.1 |
| Background modes only for what they are meant for | `UIBackgroundModes` | G 2.5.4 |
| A privacy manifest with a reason for each API that asks one, for the app and each library that uses one | `PrivacyInfo.xcprivacy` in the app **and** in each framework; upload is refused without it | A/documentation/bundleresources/describing-use-of-required-reason-api |
| Listed libraries bring their own manifest and signature | the lock file against the list | A/support/third-party-SDK-requirements/ |
| Answer on encryption | `ITSAppUsesNonExemptEncryption` in `Info.plist` | A/documentation/security/complying-with-encryption-export-regulations |

## Complete and honest

| Rule | How to check | Page |
|---|---|---|
| Final version: no placeholder, "coming soon", empty page or broken link | step 3 of the skill; open every link | G 2.1 |
| Test account or full demo mode, server on, notes on what is not obvious | step 6 of the skill; the login screens | G 2.1 |
| No hidden or undocumented feature; new ones described in the notes for review | debug screens and remote flags | G 2.5.19, 2.3.1 |
| Enough lasting value; more than a site in a frame | the screens | G 4.2 |
| No code downloaded that changes features | update libraries (over the air), web content | G 2.5.2 |
| Works on an iPad, even when made for the iPhone | on a device, or `unknown` | G 2.4.1 |
| An easy way to contact you, in the app **and** at the support address | find both | G 1.5 |
| Rights to everything in it, with proof if asked | step 5 of the skill | G 5.2 |

## Privacy

| Rule | How to check | Page |
|---|---|---|
| Policy in App Store Connect and easy to reach in the app: what, how, why, who gets it, for how long, how to erase it and take consent back | the button and the live page, beside the facts of step 2 | G 5.1.1 |
| Privacy label true, **libraries included** | code, label and policy say the same | A/app-store/app-privacy-details/ |
| Tracking across other companies' apps or sites: ask first (ATT) | ad and analytics libraries | A/app-store/user-privacy-and-data-use/ |
| Personal data sent to others, **third-party AI included**: say it and get permission first | the calls and the screen before them | G 5.1.2 |
| Health data: not for ads, not kept in iCloud, no false data written | the HealthKit calls | G 5.1.3 |
| Healthcare, finance or other sensitive services: sent by a company, not by an individual | the seller's name | G 5.1.1 (ix) |

## Accounts and users

| If the app has | Then | Page |
|---|---|---|
| accounts created in the app | deletion of the **account**, started in the app; to deactivate is not enough | A/support/offering-account-deletion-in-your-app/ |
| little that needs an account | let people in without one | G 5.1.1 (v) |
| login by Google, Facebook or another | another one that is private by design, as Sign in with Apple; read the exceptions | G 4.8 |
| content from users | filter, report with a timely answer, block, contact | G 1.2 |

## Money

| Rule | How to check | Page |
|---|---|---|
| Digital goods by in-app purchase; the exceptions are by country. **moves** | the flow and the links | G 3.1.1 |
| "Restore purchases" for what is restorable | find the button | G 3.1.1 |
| Purchases complete, visible to the reviewer, and the page says what costs extra | the text and the items | G 2.1, 2.3.2 |
| Tips and donations: read the rule before showing the button | the links and buttons | G 3.1.1, 3.2.1, 3.2.2 |
| Subscriptions: say what is given for the price before asking for it | the offer screen | G 3.1.2 |
| Paid Apps Agreement, bank and tax forms first | the person, in the console | A/help/app-store-connect/manage-agreements/sign-and-update-agreements/ |

## Children

| Rule | Page |
|---|---|
| Kids category: links and purchases behind a parental gate, no third-party analytics or ads; the choice stays | G 1.3 |
| Outside it: no "for kids" in the name, pictures or text | G 2.3.8 |
| Age questionnaire answered; without it the app is not published | A/help/app-store-connect/manage-app-information/set-an-app-age-rating/ |

## Store page and account

| Rule | Page |
|---|---|
| Name 30 and subtitle 30 characters; promotional text 170; description 4,000. Keywords: 100 **bytes**, so accents cost more | A/help/app-store-connect/reference/app-information/app-information/ |
| Screenshots of the app in use, no transparency; iPhone, and 13-inch iPad if it runs there. **moves**: iPhone Duo from April 2027 | A/help/app-store-connect/reference/app-information/screenshot-specifications/ |
| No other platform's name, price or picture | G 2.3.7, 2.3.10 |
| Privacy and support links that open, with real contact information | A/help/app-store-connect/reference/app-information/platform-version-information/ |
| 99 US dollars a year; the legal name of an individual is the public seller | A/support/enrollment/ |
| Health & Fitness or Medical apps in the EU, UK or US: say whether it is a regulated medical device. Offered in China: a filing number (ICP) may be asked | A/help/app-store-connect/reference/app-information/app-and-compliance-information/ |
| Trader status, even with no sale in the EU | A/help/app-store-connect/manage-compliance-information/manage-european-union-digital-services-act-trader-requirements/ |
| TestFlight with outside testers: the first build is reviewed, by the same guidelines | A/help/app-store-connect/test-a-beta-version/invite-external-testers/ |
