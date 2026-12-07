# maily: mobile app architecture (phase 2)

Condensed English edition of the working architecture document (German). Last updated 2026-12-07.

**What** gets built is in [PRD.md](PRD.md) (stories S1–S16, criteria K1–K11, rules D1–D15); this document says **how**. In case of conflict, the project rules (local `CLAUDE.md`) win, then the PRD. The UI target is the calm variant of the HTML prototype, not the older sketches.

Markers: **[verified]** = checked in the vendor documentation on 2026-12-07. **[Review]** = finding from an independent review, with its source, not re-checked by the author. **[Assumption]** = plausible, to be checked in the named work package. **[D, reversible]** = decided, can be changed without asking Duc. WP = work package (AP in the German original). The app UI is German; UI strings are translated here.

Nothing here has been built or tested on a device yet.

## Deviations from the original brief

The review of the brief changed four things.

| Topic | Brief | Result | Reason |
|---|---|---|---|
| MIME on the device | Parse the raw mail, e.g. with postal-mime | No MIME parser. With `format=full` Gmail delivers the parts separately; the app picks parts and decodes charsets itself. | postal-mime needs `TextDecoder` for all charsets, `Blob`, `ReadableStream` [verified]; Hermes only supports UTF-8 in `TextDecoder` [verified]. Raw would also download every attachment. |
| Incremental sync via `historyId` | historyId | Sync via two list calls (as in the Python script). | 10 quota units per sync, one code path; in testing mode the historyId often expires anyway after the weekly re-sign-in. `history.list` only if K7 is missed. |
| Android | "plan for both" | iOS first. Gmail sign-in on Android later needs a second implementation (`@react-native-google-signin`). | Google no longer supports custom URI schemes on Android [verified]. |
| Swappable provider | Provider interface | No interface. `gmail.ts` is a plain module; everything behind it only knows the type `MailRoh` (raw mail). | No abstraction without a second implementation. The seam for Outlook still exists: a second module that returns `MailRoh`. |

## 1. Overview and data flow

Everything runs on the phone. There is no server of our own.

```mermaid
flowchart LR
  subgraph Google
    OA[OAuth consent]
    API[Gmail API, read only]
  end
  subgraph Device
    AUTH[sign-in: PKCE, token in Keychain]
    GM[gmail: list, message, inline image,<br/>part selection, charset]
    SYNC[sync: reconcile, throttle, errors]
    P[parser: pure TypeScript]
    HERO[hero: toggle, filter, load once]
    DB[(cache.db: mail, cards, sync state)]
    UDB[(user.db: corrections, counters, settings)]
    UI[screens: Feed, Everyday, Mail, Settings, Review round]
    WV[Mail view: WebView without JS, CSP]
  end
  OA --> AUTH --> GM
  API --> GM --> SYNC
  SYNC --> P --> SYNC
  SYNC --> HERO
  SYNC --> DB
  DB --> UI
  UDB --> UI
  UI -->|Belongs in ...| UDB
  UI --> WV
  DB -->|raw data, always through sanitize| WV
  HERO -.->|only if toggle on: clean image URL, once| CDN[brand image server]
```

The flow in words: the sign-in module gets a token; `gmail.ts` lists message IDs and fetches each message as a `MailRoh`; `sync.ts` runs the parser on it, stores message and card in `cache.db`, and asks the hero module to fetch an image if allowed. The screens read from both databases. A correction ("Belongs in …") is written to `user.db`. The mail view only ever gets HTML that went through `sanitize()`.

**Network destinations (PRD D1), and no others:** Google sign-in, the Gmail API, a brand's image server when the toggle is on, and destinations the user taps (CTA, link, unsubscribe). No own server, no analytics or crash SDK, **no `expo-updates`** (it would be another network destination and a second way for code to reach the device).

**Dependency rule:** the parser and all `logic.ts` files import nothing from React Native or Expo. They run unchanged in Node (tests) and on the device.

## 2. Modules and key types

| Module | Responsibility |
|---|---|
| `core/types.ts` | all shared types and function signatures. Fixed in WP 1, afterwards only changed with notice. |
| `core/parser/` | mail input → card; `sanitize(html)`; hero URL filter |
| `core/gmail.ts` | Gmail calls; Gmail JSON → `MailRoh` (part selection, charset, headers, addresses) |
| `core/signin.ts` | OAuth flow, scope check, token refresh, revoke |
| `core/net.ts` | `fetch` with 25 s timeout and retry |
| `core/sync.ts` | reconcile, throttle, triggers, one run at a time |
| `core/hero.ts` | toggle, filter, load once, store file |
| `core/storage.ts` | both SQLite files, schema, all queries, change counter |
| `core/log.ts` | error log and counters without content; global error handler |
| `areas/<name>/` | screen, components and `logic.ts` of one area (Feed, Everyday, Mail, Sign-in, Settings, Correction, Unsubscribe, Review round) |

(Module names translated from German.) Folders are per area rather than flat, so each build agent owns one folder and collisions stay limited to `core/types.ts`.

The parser's output type (`Karte`, card) keeps the field names exactly as in Python (`brand`, `title`, `teaser`, `hero`, `cta`, `code_value`, `type`, `conf`, `signals`, …), so golden comparisons need no translation. A new field `personal` comes from WP 2b; `null` means the rule does not exist yet. Signatures are named function types (`export const parse: Parse = …`), not `declare function`, because importing a merely declared function would type-check and fail at runtime.

### Effective tab and corrections (S11, K2)
A pure function with a test decides where a message appears:

1. A correction of exactly this message exists → its tab (explicit intent).
2. The card has a `code_value` → Everyday (K2: a code beats any sender rule).
3. `personal === true` → not shown.
4. A rule for the sender address exists → its tab.
5. Otherwise → Everyday for TRANSACTIONAL, Feed for everything else.

If a correction targets the tab the parser would have chosen anyway, correction and sender rule are **deleted**; otherwise both are set. Only rows in the correction table are labels and count for K10.

### Everyday groups (S10)
First matching rule wins: To do (`consent_trace == 'doi'`; deadlines have no parser signal and are not in v1) · Orders and Receipts (subject patterns from the prototype, created as named Python constants in WP 2) · Notifications (notification pattern on the subject or sender domain in the platform list) · Accounts & other.

## 3. Stack

Current Expo SDK (58 today [verified]); agents read the versioned Expo docs before building.

| Purpose | Choice | Trade-off / rejected |
|---|---|---|
| Sign-in (iOS) | `expo-auth-session` (generic `AuthRequest`, code flow with PKCE) + `expo-web-browser` + `expo-crypto` | System sign-in window (Google forbids embedded WebViews [verified]); iOS client without secret. Rejected: the Google provider in expo-auth-session (deprecated [verified]); `@react-native-google-signin` is one more native SDK, kept as fallback if WP 0 fails and for Android later. |
| Token | `expo-secure-store`, this-device-only | D7. Only the refresh token is stored. |
| HTML parsing | `htmlparser2` | Pure JavaScript, runs on Hermes [Assumption]. Rejected: `cheerio` (pulls in Node packages), `parse5` (larger, not closer to lxml). |
| Charsets | own table (UTF-8, US-ASCII, ISO-8859-1, ISO-8859-15, Windows-1252), ~40 lines with test | Covers German, French, English; unknown charsets read as UTF-8 and counted. A library gets added once that counter is > 0. |
| Storage | `expo-sqlite`, two files | Queries by tab, date, sender; storage location selectable. Rejected: MMKV, JSON files. |
| Mail view | `react-native-webview` | Settings in section 6. |
| Images | `expo-image`, local files only | Filter and "once per URL" must apply before loading, so no remote URL goes directly to the image component. |
| Lists / navigation | `@shopify/flash-list` v2; `expo-router` with tabs (Feed, Everyday) + stack, depth at most 2 | |
| State | no state library; change counter in storage with `useSyncExternalStore` | The truth lives in SQLite; a store library would be a second truth. |
| Network state | **no NetInfo** | "Offline" = the last sync failed on the network; retry every 20 s in the foreground. NetInfo checks reachability via a Google host by default [Assumption], a destination outside D1. |
| Tests | `node --test` with Node's built-in TypeScript | One command. Rejected: jest-expo. |
| Crash reports | no library (D9), TestFlight only | Rejected: Sentry. |
| Background | nothing (PRD) | Rejected: `expo-background-task`. |

Also: React Compiler on, no barrel files, design tokens in one file, all visible texts in one file (protects D13), measure only in release builds, `console` fully removed in release (D8).

## 4. Sync

### Windows [D, reversible]
First fetch and ongoing sync: last **30 days**. Kept locally: **90 days**. Feed shows 14 days, Everyday 30 days. Messages between day 31 and 90 stay as they last were and are shown nowhere in v1; they are a reserve for "Following".

### Quota [verified]
6,000 units per user per minute. A full `messages.get` costs 60, `messages.list` 5. So at most 100 full messages per minute; that is Google's limit, not the app's. `sync.ts` throttles to **90 message fetches per rolling minute**, four in parallel, with an initial burst allowed, so ten new messages on open arrive in a few seconds (K7).

### First fetch (S4, K8)
1. List IDs for the last 30 days, excluding sent and drafts, plus the same query with `is:unread`. 10 units per 500 messages.
2. Fetch newest first, parse, store one by one. The Feed fills visibly; progress in words ("412 of 800 messages · keep the app open").
3. First cards ≤ 15 s; the newest ~90 messages ≤ 45 s [Assumption, WP 7 measures]; then ~90 per minute (1,000 messages ≈ 11 min). The earlier target "1,000 messages in 90 s" was unreachable with this quota.
4. iOS suspends the app in the background soon. The fetch resumes on next open and skips stored IDs.

### Ongoing sync (S5, S13)
Same flow, but almost all IDs are already there: fetch missing ones, delete those gone from the 30-day window, update unread status, delete beyond 90 days. Cost without new mail: 10 units. Triggers, at least 15 s apart, one run at a time: app comes to the foreground; pull to refresh; every 20 s while **Everyday** is open; every 20 s while offline. The Feed holds a snapshot of shown IDs: at the top new cards are inserted, otherwise a "3 new" hint appears. Everyday takes new rows at once. Switching to `history.list` later only changes the inside of the sync function.

The app stores Gmail's `UNREAD` label but shows it nowhere in v1 and changes nothing in Gmail (D6). There is no background work: without a server there is no push, and iOS background tasks run when iOS wants [verified].

### Error cases
| Case | Behavior |
|---|---|
| Access token expired (401) | refresh once, retry |
| Refresh token invalid (`invalid_grant`; every 7 days in testing mode) | data stays visible, banner "Sign-in expired … Sign in again" (S14) |
| Re-sign-in with same / different account | same: continue without first fetch; different: ask "Delete the old account's data?", otherwise discard the new sign-in (no mixing) |
| Consent without Gmail checkbox (S1) | store nothing, "Without read access …", "Try again" |
| No network | state offline, banner "Offline · as of 09:12", retry every 20 s |
| 429, rate limit, 5xx, timeout (25 s) | retry quietly after `Retry-After`, else 2, 4, 8 s; after **3** failures "Gmail isn't responding right now · Try again" |
| Parser throws on a message | store as TRANSACTIONAL with `conf: low` and subject only (when in doubt, Everyday), log the error without content, continue |

### Gmail JSON → raw mail
`format=full` returns a tree of parts; text parts come base64url-encoded in the **message's charset**, not guaranteed UTF-8 [Review]. `gmail.ts` rebuilds Python's behavior function by function, each with a test table taken from Python: part selection (modeled on `get_body`), charset decoding, header unfolding and RFC 2047 decoding, address parsing (modeled on `parseaddr`), inline images and attachment names. A Python comparison script checks this against real mail before `gmail.ts` is built.

## 5. Parser port: Python reference → TypeScript

**Ground rule:** Python stays the reference and the port follows it. Every rule change happens first in Python, is measured with the measurement script, and is then carried over. Known Python bugs (case-sensitive header lookup, the CTA extractor receiving the display name instead of the address, a `<head>` search that matched `<header>`, the authentication check) are fixed in Python first, with measurements before and after.

**Patterns are exported, not retyped.** A golden script writes all regex constants and word lists from Python to a JSON file (pure ASCII, so invisible characters survive). TypeScript loads them through a small translator that knows character classes: `\w`, `\W` and `\b` become Unicode property equivalents, Python-only constructs make the translator **throw**, so a new untranslatable rule fails in a test instead of silently running wrong. The one inline-flag construct (`(?-i:…)`) has no counterpart on Hermes and is split into two constants in Python. `\d` matching non-Latin digits only in Python is accepted.

**Code points, not UTF-16 units.** Python counts code points, JavaScript UTF-16 units, so an emoji counts twice and can be cut in half. Length thresholds, slices and match windows go through code-point helpers; `.length`, `.slice` and `.substring` on strings are banned inside the parser folder by a lint script. Smaller Python quirks (`isalpha`, `capitalize`, tie-breaking in `most_common`, stable sort, `html.unescape`) each get a test case.

**lxml vs htmlparser2.** lxml repairs broken HTML, htmlparser2 does not. Rules that count positions are affected, so a small DOM layer offers exactly the operations used and adds missing `<html>/<head>/<body>` when counting.

**Golden tests.** For every `.eml`, the Python script writes the parser input, the resulting card and the sanitized mail HTML.

| Set | Source | Runs |
|---|---|---|
| public | invented fixtures, extended with mechanics cases (broken HTML, ISO-8859-1 / Windows-1252, emojis, text only, HTML only, `cid:` hero, duplicate headers, a 200 KB message, nested multipart) | in the check command and in test mode on the device |
| private | real mail in local, git-ignored folders | locally only; prints counts and field names, values only on request |

**Acceptance:** public 100% field-exact. Private: `type`, `conf`, `code_value`, `unsub`, `personal`, `signals` equal for all messages; every other difference fixed or documented with field name and cause (no content).

**Performance (targets, not measurements):** on the iPhone release build, median ≤ 150 ms and 95% ≤ 500 ms per message. The quota (~670 ms per message) is slower than the parser. No worker thread; sync yields between messages. Test mode measures the slowest rule per message, limit 50 ms on the 200 KB fixture.

**Maintaining two parsers:** change Python, measure, regenerate goldens, run checks. Patterns move automatically; only changed logic is ported by hand. Bumping the parser version makes the app re-parse stored raw data offline.

## 6. Privacy and security: no network beyond D1

### What lives where
| Data | Location | In backup |
|---|---|---|
| Refresh token | Keychain | no |
| Access token | memory | no |
| Raw mail, cards, sync state | `cache.db` in the cache directory | no (D10) |
| Hero images | files in the cache directory | no |
| Corrections, sender rules, unsubscribed-on, counters, settings, review result, error log | `user.db` in the documents directory | yes; contains message IDs and sender addresses, no mail text |

Two files because the documents directory goes into iCloud backup. The cache is derivable; if iOS clears it, the next sync refetches. Database encryption (SQLCipher) is not in v1 and is to be decided before the first outside tester. Sign out revokes the token at Google and deletes Keychain entry, both files and images; delete-data does the same without revoking.

### Mail view: load nothing (S8, D2, D3, D5)
Three layers:
1. **`sanitize(html)`** (port of the Python function): a strict CSP (`default-src 'none'`, images and fonts only as `data:`) and DNS prefetch off as the first elements of a guaranteed `<head>`; remote addresses in `src`, `srcset`, `background`, `poster` and CSS `url(` neutralized; `<link>`, meta refresh, `<script>`, `<iframe>`, `<object>`, `<embed>`, `<form>`, `<base>` removed. Changes land in Python first.
2. **WebView:** JavaScript off, `about:blank` base URL, link preview off, incognito, no cache, no cookies, no file access, no multiple windows, no data detectors.
3. **The navigation callback decides everything:** only the initial load is allowed; anything else is refused and, if it was a user tap, leads to a prompt to open it in the system browser.

Trade-off: the origin allow-list is deliberately `['*']`. With a narrow list, react-native-webview opens non-matching navigations **itself** without asking the callback [Review], so a meta redirect in a mail could have opened a tracker in the browser. iOS link preview is on by default and loads the target on long press [Review]. The mail view only accepts the type produced by `sanitize()`, so raw mail HTML cannot be displayed.

### Hero images (D4, R6)
Toggle "Load images in cards", default **off** until Duc decides (PRD F1). When on: filter before loading, load during sync rather than on display, no cookies, neutral user agent without the app name, no referrer, at most 2 MB, `image/*` only, once per URL and device. React Native's `fetch` follows redirects on its own [Assumption]; the final address is checked against the same filter and the image is discarded if it fails, but that one request has already happened (residual risk, named in the toggle's explanation). Known gap: an identifier hidden as a random path without parameter names is not detected. `cid:` images come from Google and are independent of the toggle.

### Unsubscribe from a brand (S12)
One-click (RFC 8058) only if one-click is set, the URL is `https`, and the authenticity signal holds (DKIM passed according to `mx.google.com` **and** DKIM domain matches the sender domain). Then, after confirmation, a `POST` without cookies. Otherwise link in the system browser, `mailto:` in the mail app, or "No way to unsubscribe found · Open in Gmail". Offline: no queue.

### Logs, crashes, counters (D8, D9)
One logging module is the only write path; allowed fields are time, level, error name, HTTP status, duration, counter value. A global error handler replaces exception messages (which may contain mail text) with the error name before rethrowing; render errors are caught by a root error boundary. To be proven on the device in WP 13. `console` is stripped in release builds and banned outside the logging module. Counters for K4, K6–K8, K10, K11 and signal frequencies are stored as daily numbers.

### Privacy acceptance (WP 13)
Release build on the iPhone, test account with invented messages only, full run S1–S16, with a device-level proxy and a DNS log. Only D1 hosts are allowed. Leak test messages point every possible remote reference (image, `srcset`, CSS background, `@import`, font, prefetch/preconnect links, meta redirect, form, iframe, SVG image, video poster, `<object>`) at control hosts; open, scroll and long-press must produce 0 requests and 0 DNS queries. Hero with toggle on: exactly 1 request over 3 app starts, no referrer, no cookie on the second image, redirect to a tracking host discarded. A deliberate crash with mail text in its message must leave 0 hits in log, export and crash report.

## 7. Google configuration

iOS OAuth client in the existing Google Cloud project (testing mode); a development build is required because Expo Go cannot use the custom URI scheme. PKCE with S256, no secret [verified]. In testing mode, consent and refresh token expire after seven days, with at most 100 test users [verified]; the app handles this with S14. Possible way out without verification: publish the app to "In production" without submitting for review. According to Google this lifts the 7-day limit, while the warning page and 100-user cap remain for unverified apps [verified]; whether this holds for the restricted Gmail scope is not confirmed (question 2). Beyond 100 users only Google's review remains (PRD R2).

## 8. Build and test

The iPhone is built from Windows via EAS Build only. All native packages go into WP 1, because every missing package later costs a cloud build. Explicitly excluded: `expo-updates`, NetInfo, Sentry, background tasks. The UI can be built with demo cards (generated from the goldens) in a browser or Android emulator; sign-in, WebView checks and measurements only count on the iPhone. `npm run check` = type check + `node --test` (public goldens, logic, Gmail mapping, charsets) + a lint script for the bans above.

## 9. Risks

| # | Risk | Mitigation |
|---|---|---|
| 1 | Sign-in on the iPhone doesn't work as assumed | WP 0 is a spike only for this; fallback `@react-native-google-signin` |
| 2 | Something loads after all (WebView, hero) and breaks the core promise | three layers, hero default off, proxy + DNS acceptance in release build (WP 13) |
| 3 | Port differs from Python or drifts later (PRD R4) | pattern export, code-point helpers, public and private goldens, parser version |
| 4 | Gmail part parsing differs from Python's `email` | comparison on real mail before building; test tables from Python |
| 5 | Rule quality optimistic (PRD R3); no rule for personal mail yet (PRD R7) | "when in doubt, Everyday", corrections, review round (K1); without a measured rule personal mail is **not** hidden but lands in Everyday |
| 6 | First fetch takes minutes for large mailboxes (quota) | newest first, Feed usable after seconds, progress, resume after interruption |
| 7 | Codes arrive late (PRD R5) | 20 s polling while Everyday is open; not solvable further without a server |
| 8 | Weekly re-sign-in (PRD R1) | S14 without data loss; question 2 |
| 9 | Hermes regex slow on long messages | per-rule measurement in test mode, limit 50 ms |
| 10 | Windows without a Mac: every native change is a cloud build | all native packages in WP 1; UI on demo data |
| 11 | The name "maily" is already in use elsewhere | bundle ID changeable until first store upload; trademark check before the beta |

**Decided, reversible:** area folders, system font, throttle 90/min, sync via lists, own charset table, no NetInfo, no SQLCipher in v1, hero default off until decided, hide personal mail only after a measured rule, no deadlines in v1, no mute in v1.

## 10. Work packages (each one is a ticket)

For all: touch only the named files; shared files (types, texts, theme, package manifest, app config) only with notice after WP 1; numbers in reports come from a run after the change; never real mail content in ticket, diff or report.

| WP | Goal | Predecessors | Acceptance |
|---|---|---|---|
| 0 | Spike: prove sign-in and one Gmail fetch on the iPhone with `expo-auth-session` (throwaway branch) | Duc: Google setup and question 1; parallel to 1, 2 | Consent → subject of one message on screen; survives app restart without re-sign-in; scope visible. Report answers: does `credentials: 'omit'` leak cookies, can the user agent be set, which URL opens a thread in the Gmail app |
| 1 | Skeleton: empty buildable project with all native packages and fixed interfaces | none | `npm run check` green; app starts with two empty tabs; dev build contains all packages; types complete; no `console` call from `src/` in the release bundle; lint script has one deliberately red example per ban |
| 2 | Python: golden generator and groundwork | Python bug fixes from the main session merged | Golden files and pattern export exist; private golden folders confirmed git-ignored; measurements before/after the Python changes; comparison script run by Duc, differences counted per field |
| 2b | Python: "personal mail" rule, measured on real mail | WP 2; Duc labels personal yes/no | On the test half **no** automated mail and no code mail marked personal; otherwise `personal` stays `null` and the app hides nothing |
| 3 | Parser port: `parse()` in TypeScript equal to Python | WP 1, 2; parallel to 4, 5, 6, 8a | Public goldens 100% field-exact; private run meets section 5; translator throws on `(?-i:`; deviation list complete |
| 4 | Storage: both databases with all queries | WP 1; parallel to 3, 5, 6 | Self-test: write, read, 90-day cut, correction with sender rule, daily counters, delete functions leave empty files; `cache.db` in the cache directory |
| 5 | Gmail and sign-in (S1, S14) | WP 0, 1, comparison result; parallel to 3, 4, 6 | Sign-in screen with both S1 notes; no Gmail checkbox stores nothing; list, message, inline image; forced `invalid_grant` shows the banner; same/different account handled |
| 6 | Feed and Everyday UI on demo data (S6, S7, S9, S10, S15) | WP 1, 2; parallel to 3, 4, 5 | Screenshot pairs prototype vs app for all card types and empty states; no unread count; brand color only on circle, discount figure, dot |
| 7 | Sync (S4, S5, S13) | WP 3, 4, 5, 6 | First fetch on Duc's account with timings; resume without duplicates; second start: 2 list calls, 0 message calls; new mail in open Everyday within 20 s; Feed doesn't jump; airplane mode banner comes and goes; every error row triggered once; everything stays unread in Gmail |
| 8a | Sanitize: extended in Python and ported | WP 2 and the `<head>` fix; parallel to 3–6 | Golden mail HTML equal; mail without `<head>` but with `<header>` gets the CSP in a real `<head>`; all listed elements removed |
| 8b | Mail view (S8) | WP 8a, 4; parallel to 7 | Settings exactly as section 6; header and attachment names; plain text wrapped; link tap asks and opens the browser; meta redirect and long press trigger nothing |
| 9 | Hero (D4) | WP 4, 3; parallel to 7, 8b | Toggle off: 0 requests. On: one request per URL over two syncs, no cookie, no referrer, neutral user agent; tracking redirect discarded and counted; `cid:` hero independent of the toggle |
| 10 | Correction (S11) | WP 7; WP 11 follows, not in parallel | Card changes tab with Undo; next message from the same address follows the rule; one with a code lands in Everyday; correcting back deletes row and rule; survives restart, re-parse, refetch; K10 counter rises |
| 11 | Unsubscribe and Settings (S12, S2, S3) | WP 10, 9 | One-click only with `https` + authenticity signal, tested against a control host, **never** real brands; all five S12 cases; "Unsubscribed on …"; Settings with image toggle, sign out, delete all data, afterwards no token and empty databases |
| 12 | Review round, counters, export, test mode (S16) | WP 7, 10 | Review round with the three questions and a count; export of numbers only (no address, subject, message ID); test mode: public goldens 100% on the iPhone, timings vs targets, last 200 log entries, crash button in three variants |
| 13 | Privacy acceptance (D1–D12) | WP 8b, 9, 11, 12 | The full list in section 6, in a release build, with proxy and DNS logs as evidence (host names and counts only) |
| 14 | Measurement run: accept phase 2 on real use | all | One week of use by Duc including one survived re-sign-in; report with K6–K8, K10, signal frequencies, charset counter, discarded heroes |

Not in v1: mute, Following, brand detail, deadline detection, order status, attachment download, background fetch, Android.

**Waves:** A = 0, 1, 2 · B = 2b, 3, 4, 5, 6, 8a · C = 7, alongside 8b, 9 · D = 10, then 11, alongside 12 · E = 13, 14.

## 11. Open questions for Duc

1. **iPhone and Apple account:** Is the test device an iPhone, and may maily use an existing Apple developer account with EAS? Plus two manual steps: register the device for internal builds and turn on developer mode on the iPhone.
2. **Google status (PRD R1):** After WP 0, switch to "In production" (unverified) as a test to get rid of the weekly re-sign-in? Duc's click, reversible.
3. **Hero images (PRD F1):** Default on or off? The toggle is built with default off.
4. **Who uses v1:** Only Duc at first, or the 20 testers right away? Testers add a privacy policy (PRD F3), Apple's beta review (PRD R8), a decision on SQLCipher, and the platform question (PRD F2; the architecture is iOS first, Android needs the second sign-in).
5. **Retire Python?** Once the TypeScript port is proven equal, may measurement move to the TS parser and Python be dropped (one parser instead of two), or does Python stay the permanent reference as in the project rules?
