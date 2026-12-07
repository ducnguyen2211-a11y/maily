# maily – PRD (Beta / MVP)

Last updated 2026-12-07 · Owner: Duc (product lead) · Readers: Duc (PM) and coding agents that build tickets from it.
This document describes **what** and **why**. The **how** is in `ARCHITECTURE.md`. The decisions in the project rules (local `CLAUDE.md`) remain binding; if they conflict with this PRD, the project rules win and this PRD is adjusted.

Markers: **[D]** = decided (Duc / project rules). **[D, reversible]** = decided in the PRD, can be changed without asking if measurements argue against it. **[Question]** = Duc's decision, see section 6.
All brands, codes and examples here are invented.

The app UI is German; UI strings are translated here.

---

## 1. Problem, users, non-goals

### Problem
Newsletters you actually want to read get lost between login codes, receipts and ads. The inbox treats everything the same: one list, one unread count, no end. At the same time you cannot answer simple questions. Whom do I follow, since when, how much do they send, and can they see whether I open?

maily shows the same Gmail messages in two calm views:
- **Feed**: PROMOTION and INFORMATION as cards, the brand as sender, ends with "That's it." ("Das war's.").
- **Everyday**: TRANSACTIONAL, meaning everything that concerns only you (codes, orders, receipts, deadlines, personal platform notifications).

Guiding question for the type **[D]**: *Does the content concern only you?* Yes → Everyday. When in doubt → Everyday (a missed code is worse than a superfluous row).

### Target users
1. **Duc himself** (one Gmail account, iPhone/Android, mail in German, French, English). From day 1.
2. **~20 beta testers** from Duc's circle with a Gmail account, registered as test users in Google's testing mode (max. 100). From the "Beta" milestone.

### Non-goals (Beta)
- Not a mail client: no replying, sending, deleting, archiving or marking as read (scope `gmail.readonly` only **[D]**).
- **Personal mail** (from people, conversations without bulk-mail characteristics) is not shown as a card. It stays in Gmail. **[D, reversible]** *(adjusted 2026-12-07: the parser has no rule for this yet. It will first be built and measured in Python (ARCHITECTURE WP 2b). Mail is only hidden if the rule does not wrongly hide any automated mail on the test half; until then, personal mail lands in Everyday)* Reason: the three types describe automated mail; a private message in Everyday would be wrong, in the Feed even more so.
- No server, no AI on mail content, no analytics SDK, no ads **[D]**.
- No follower counts, no public brand profiles, no brand integration **[D]**.
- No background fetch, no push notifications (see 4 and 6) **[D]**.
- No provider other than Gmail **[D]**.

---

## 2. Success criteria

All measurements are produced **on the device** and only leave it if the user exports them (S16). Only numbers are exported, never mail content, senders or subjects.

| # | Criterion | Beta target | How measured |
|---|---|---|---|
| K1 | **Feed/Everyday correct** on fresh mail | ≥ 95% | Duc freezes the rules on a cutoff date. Then, in the review round (S16), he labels 100 messages that arrived **after** the cutoff and were never used to build rules. No rule changes until the measurement. Current state 139/143 (97%) was tuned on the same messages, so it is optimistic. Testers: 30 random messages each in the review round, export of the count. |
| K2 | **No code in the Feed** | 0 cases in the review round; every case is a blocker bug | Review round asks per message "contains a code you need?". Code message in the Feed = error. |
| K3 | **Code false positives** (customer number or similar taken as a code) | ≤ 1 per 100 messages | Review round: "Code detected correctly? yes / wrong / no code". |
| K4 | **Share of Feed cards with an image** (hero or discount figure) | ≥ 50% (measure the base rate first, set the target afterwards) | Counter on the device: total Feed cards, of which with hero, with discount figure, fallback. |
| K5 | **Wrong hero image** (logo, pixel, footer banner) | ≤ 2% of cards with a hero | Review round: "Image fits? yes/no" for cards with a hero. |
| K6 | **Time to Feed** after app start (data already on the device) | p50 ≤ 1 s, p90 ≤ 2 s until stored cards are visible | Timestamp app start → first card rendered, logged locally. |
| K7 | **Time to new mail** after app start (Wi-Fi) | p50 ≤ 5 s, p90 ≤ 10 s | App start → last new card visible. |
| K8 | **First fetch** (30 days) | first cards ≤ 15 s; the newest ~90 messages ≤ 45 s; after that ~90 messages per minute (140 messages ≈ 1.5 min, 1,000 messages ≈ 11 min), with progress and a "keep the app open" hint *(adjusted 2026-12-07: Gmail allows 6,000 quota units per user per minute and a full message costs 60, so at most 100 messages per minute; "1,000 messages in 90 s" was unreachable)* | Timestamp login → first card / fetch complete. |
| K9 | **Crash-free sessions** | ≥ 99.5% | Crash reports from TestFlight or Google Play Console (no SDK of our own). |
| K10 | **"Belongs in …" corrections** | ≤ 3 per 100 newly shown messages, trend falling | Counter on the device: corrections / shown messages. Caution: this is a lower bound of the error, users don't correct everything; K1 is the hard number. |
| K11 | **Usage** | Duc: on ≥ 5 days/week over 4 weeks. Testers: ≥ 10 of 20 still open it weekly in week 3 | Counter of active days on the device, in the export. |

In addition, per export (required by the project rules): **how often signals occur at all** (unsubscribe header, one-click, tracking pixel, consent trace, footer sentence), as a share of bulk mail. This decides whether "brand detail" works without empty states.

**Stop criterion:** If K1 is below 90% after the first measurement, or K2 > 0 after two correction rounds, testers are not expanded; the classifier question (phase 4) comes first.

---

## 3. Beta features (MVP)

### Mail scope **[D, reversible]**
- Fetched: messages from the last **30 days** at first login, afterwards only new ones. Not: Sent, Drafts, Spam, Trash.
- Kept locally: at most **90 days**, older ones are deleted.
- Feed shows messages from the last **14 days** (as in the prototype), Everyday the last 30 days, older codes collapsed.
- Gmail categories (`CATEGORY_PROMOTIONS` etc.) are only a comparison value, never the decision.

### Stories

**S1 – Sign in with Google**
As a user I want to sign in with my Gmail account so that maily can read my mail without a server seeing it.
- Given the app is freshly installed, when I open it, then before login I see one sentence on what maily reads ("read only, stays on this device") and a note that Google will show "app not verified".
- When I tap "Sign in with Google", then Google asks only for read access to Gmail (`gmail.readonly`) and no other Gmail permission.
- Given I uncheck Gmail on Google's consent screen, when I come back, then the app says "Without read access to Gmail, maily can't show anything" with a "Try again" button and stores nothing.
- Given login succeeds, then S4 starts without a further step.

**S2 – Sign out and disconnect the account**
- Given I am signed in, when I tap "Sign out" in Settings and confirm, then access is revoked at Google, all local data is deleted (as in S3), and I see the login screen.
- Given I am offline, when I sign out, then local data is still deleted, and the app says that revocation at Google is still pending, with a link to the Google account page "Third-party access".

**S3 – Delete data**
- Given I am signed in, when I tap "Delete all data on this device" and confirm ("cannot be undone"), then mail, cards, image cache, corrections and measurements are deleted; the sign-in remains, and the next start behaves like S4.
- Check: after deletion the app storage contains no mail content (database empty, image cache empty).

**S4 – First fetch**
- Given I have just signed in, then the app fetches the messages of the last 30 days and shows progress in words ("412 of 800 messages · keep the app open"). *(adjusted 2026-12-07: first fetch takes minutes for large mailboxes, see K8)*
- Given the first messages are processed, then I already see the Feed before the fetch is finished (K8: ≤ 15 s), newest first.
- Given the app is closed during the fetch, when I open it again, then the fetch resumes and does not reload what was already processed.
- Given the fetch is finished, then no message in Gmail is marked as read or changed in any other way.

**S5 – New mail on open**
- Given the app was closed, when I open it, then I immediately see the stored cards (K6) and then new mail without further tapping (K7). The Feed does not jump under my finger: new cards appear at the top with the hint "3 new" until I scroll up or tap.
- When I pull down in Feed or Everyday, then it fetches again.
- Given the app is in the foreground and Everyday is open, then it checks for new mail every 20 s, so that a code I just requested appears without pulling **[D, reversible]**.
- **Honest consequence [D]:** There is no background fetch. A code that arrives while maily is closed only appears after maily is opened, plus fetch time (target ≤ 10 s). For codes, maily does not replace the Gmail notification. This is stated once in onboarding and as an empty state in Everyday (S15).

**S6 – Feed**
- Given there are PROMOTION or INFORMATION messages from the last 14 days, then the Feed shows them as cards, newest first, grouped by "Today", "Yesterday", weekday, date.
- Header: "Feed" and "N brands · M messages". **No unread count**, no badge on the app icon.
- Given a brand sends ≥ 4 messages per week (daily newspaper), then only the newest issue is in the Feed, below it "5 older issues from Kiezblatt"; tapping expands them directly below.
- Given I reach the bottom, then it says "That's it." and "Codes, orders and notifications are under Everyday." Nothing loads after that.
- Bottom navigation: Feed, Everyday (Following only later).

**S7 – Feed card**
- Every card is white with a thin border. The brand color (accent from the mail) appears **only** in the logo circle (initials), the discount figure and the code/CTA accent, never as the card surface **[D]**. If there is no accent, a muted color is chosen stably from the brand name.
- Content in this order, each only if present: header (logo circle, brand, "2 hrs ago", type chip PROMOTION/INFO) · hero image · title · teaser (max. 3 lines) · expiry ("3 days left") · code with "Copy" · CTA button · footer ("Unsubscribe", "Belongs in Everyday" ("Gehört in Alltag")).
- Given the message is PROMOTION with a discount and no hero, then the card shows the discount figure large ("−20%").
- Given there is neither hero nor discount, then the card shows text only, title slightly larger, teaser up to 4 lines.
- Given the hero image is on a known tracking host or fails to load, then it is dropped without leaving a gap.
- Given I tap title, teaser or hero, then S8 opens. Given I tap the CTA, then the link opens in the system browser (this is a deliberate user action; the link may be a redirect service of the brand).
- Given I tap "Copy", then the code is on the clipboard and a hint confirms "WINTER20 copied".
- Fields the parser cannot find reliably stay empty; the card invents nothing.

**S8 – Open a message without loading remote content**
- Given I open a message, then I see the original HTML in a view that **loads nothing from the network**: no images, no fonts, no CSS, no scripts. Embedded images (contained in the message itself) and the already loaded hero image may appear.
- At the top: "‹ Back", subject, sender, date, and "Open in Gmail".
- Given I tap a link in the message, then it opens in the system browser, not in the message view.
- Given the message has attachments, then their names are listed at the bottom with "Open in Gmail" **[D, reversible]** (no attachment download in the beta).
- Given the message has no HTML, then the text is shown with readable wrapping.
- Check: test message with a remote image, CSS, font and pixel on our own control host; opening produces 0 requests there.

**S9 – Everyday: codes**
- Given there is a TRANSACTIONAL message with a code that is still valid, then it sits at the top of Everyday as a dark code card: sender, "2 min ago", code large (6 digits as "482 913"), "Copy" button, expiry.
- Expiry: Given the message states a validity ("valid for 10 minutes"), then the card counts down live ("expires in 8 min") and afterwards becomes "expired (was valid 10 min)". Given the message states none, then it says "Expiry not in the message" and after 30 minutes "probably expired".
- Expired codes move under "Older codes (N)", collapsed.
- Header: "1 valid code" or "No valid code right now".
- Copying puts the code on the clipboard only on tap, never automatically.

**S10 – Everyday: orders, receipts, to do, notifications**
- Given TRANSACTIONAL messages without a code, then they appear as rows (brand color dot, title, "Brand · time", button) in groups, in this order, non-empty groups only:
  1. **To do**: confirmation links (double opt-in); deadlines on your own account ("Payment due Dec 15") only later. *(adjusted 2026-12-07: there is no parser signal for deadlines; in the beta the group contains only confirmation links)*
  2. **Orders**: order, shipping, delivery.
  3. **Receipts**: invoice, receipt, account statement.
  4. **Notifications**: personal platform notifications (comment, mention, citation, weekly recap, new sign-in on a device) **[D]**, example: "Lena K. commented on your post · Kreisnetz".
  5. **Accounts & other**: the rest.
- Button: the message's short CTA ("Track shipment"), otherwise "Open" (S8).
- Order status as a progress bar and amount/PDF as in the sketch are **not** MVP.

**S11 – "Belongs in …" correction**
- Given a card in the Feed, when I tap "Belongs in Everyday", then it disappears from the Feed, appears in Everyday, and a hint shows "Gartenblatt: moved to Everyday · Undo". Conversely, in Everyday "Belongs in the Feed" (target type INFORMATION).
- Given I have corrected a message, then the correction also applies to future messages **from the same sender address** **[D, reversible]**. Exception: if the parser detects a one-time code in a future message, it still lands in Everyday (K2 takes precedence).
- Given I correct a message back to the parser's type, then the correction is deleted.
- Corrections stay on the device, survive restart and refetch, and count for K10. They are the later labels for a classifier.

**S12 – Unsubscribe from a brand**
- Given the message has `List-Unsubscribe` with `List-Unsubscribe-Post: List-Unsubscribe=One-Click` (RFC 8058) **and** the DKIM check passed according to Gmail **and** the DKIM domain matches the sender domain *(adjusted 2026-12-07: DKIM pass alone only proves some signature, not the sender; only the entry from mx.google.com is evaluated)*, when I tap "Unsubscribe", then the app asks "Unsubscribe from Gartenblatt? maily can't undo this." and after "Unsubscribe" sends the one-click request. Afterwards: "Unsubscribe request sent. It may take a few days until no more mail arrives."
- Given only an HTTP unsubscribe link (header or message body), then "Unsubscribe" opens this link in the system browser.
- Given only a `mailto:` unsubscribe, then the system mail app opens with a prefilled message (maily itself sends nothing, the scope is read only).
- Given none of these, then the app says "No way to unsubscribe found" and offers "Open in Gmail".
- Given the one-click request fails (offline, error), then the app says so and offers the link as a fallback.
- The app remembers that I unsubscribed and shows on later messages from this brand "Unsubscribed on Dec 7 – still arriving".

**S13 – Offline**
- Given there is no network, when I open the app, then I see the stored cards and a narrow banner "Offline · as of 09:12". Copying, opening a message (S8) and corrections work.
- Given the network comes back, then the app refetches without tapping (within 20 s, as long as it is in the foreground) and the banner disappears. *(adjusted 2026-12-07: without a network-sensor library, which would itself query a Google host; instead a new attempt every 20 s)*
- Given I tap "Unsubscribe" (S12) while offline, then nothing is stored in a queue; the app says "Only works with internet".

**S14 – Sign-in expired or revoked**
- Given Google rejects the stored access (expired, revoked, password changed), then all local data stays visible, and at the top it says "Sign-in expired – new mail only arrives after signing in again" with a "Sign in again" button.
- Given I sign in again with the **same** account, then it continues without data loss (no new first fetch). Given a **different** account, then the app asks whether the old account's data should be deleted; without deleting, no mixing.
- Note: in Google's testing mode, the sign-in expires after 7 days (see risk R1). For testers this case is therefore a normal weekly event, not a rare one.
- Given Gmail responds with overload or a server error, then the app retries quietly; only after 3 failed attempts does "Gmail isn't responding right now · Try again" appear.

**S15 – Empty states** (required; the sketches only show the ideal case)
- Feed empty (14 days): "No newsletters or offers in the last 14 days."
- Feed with no new mail today: day groups as usual, ending "That's it."
- Everyday without a valid code: "No valid code right now. New codes appear as soon as maily is open." (honest consequence of S5).
- Everyday completely empty: "No codes, orders or receipts in the last 30 days."
- First fetch without results: "No newsletters, offers or receipts found in the last 30 days. maily doesn't show personal mail."
- Card without hero, teaser or CTA: remains a valid card (header and title only).

**S16 – Review round and measurements**
- Given I open Settings → "Review round", then the app shows N random messages one after another (Duc: 100, testers: 30) from the period after the cutoff, each with subject and preview, and asks: "Feed / Everyday / Personal", "Code detected correctly?", and for a hero "Image fits?".
- Given the round is finished or aborted, then the app shows the count (e.g. "28 of 30 correct, of which code messages 4, 0 in the Feed").
- When I tap "Share measurements", then the system share sheet opens with a text file that contains **only numbers**: K1–K8, K10, K11, signal frequencies, app version, rule version. No senders, subjects, addresses or message IDs. Check: export a round on a test account and search the file.

**MVP scope: 16 stories (S1–S16).**

---

## 4. Later (not MVP), prioritized

| Prio | Feature | Why this order |
|---|---|---|
| 1 | **Mute** (hide a brand from the Feed, local, reversible; messages stay in Gmail) | Small, local, takes pressure off unsubscribing. Without this feature, "Unsubscribe" is the only way out. |
| 2 | **Following**: number of brands with an unsubscribe header, messages per week, "you rarely read this", filter Most / Rarely read / New (sketch 8) | Core idea of the product, but needs months of data; a 30-day fetch is not enough for "since when". Prerequisite: a longer lookback with metadata only. Caution: "read" comes from Gmail; what you read in maily stays unread in Gmail (read-only scope) → the number is wrong for maily users. Before building, clarify whether "read" is shown at all. |
| 3 | **Brand detail**: numbers, weekly bars, consent trace (confirmation mail with date, footer sentence verbatim, derived purposes, note "only the brand can prove the exact wording", otherwise "not found"), tracking ("can see whether you open", tracking pixel in X of Y messages) (sketch 9) | Current signal frequency: consent trace 5 of 26, footer sentence 2 of 26. The view would mostly show "not found"; build only after beta signal numbers (S16). The tracking part holds up better (pixel 16 of 26). |
| 4 | **Notifications** for codes | Only reliable with a server (Gmail push → server → device), contradicts "no server". Until then S5 remains the honest solution. |
| 5 | **Outlook** (Microsoft OAuth) | Next provider per decision; only once the Gmail beta holds K1/K2. |
| 6 | **IMAP with app password** (GMX, web.de, Yahoo) | Highest effort per provider; the app password is a hurdle for users. |
| – | Others, unordered: order status progress and amount in Everyday, opening attachments, classifier from corrections, Google verification (CASA), multiple accounts, search. | |

---

## 5. Privacy and tracking rules (testable)

Every rule has a check that runs before every beta version. Test account: a dedicated Gmail account with invented test messages only (like `fixtures/`), never real mail.

| # | Rule | Check |
|---|---|---|
| D1 | Mail only travels from Google to the device. The app only talks to: Google sign-in, the Gmail API, hero image hosts (D4), and destinations the user taps (CTA, link, unsubscribe). | Network capture (device-level proxy **and** DNS log) in the release build over a complete test run S1–S16: no other hosts, not even DNS queries. No `expo-updates`. *(adjusted 2026-12-07: DNS prefetching and over-the-air updates would otherwise be invisible network destinations)* |
| D2 | Tracking pixels are **never** loaded (1×1, invisible, known tracking hosts), neither in the card nor in the message view. | Test message with a pixel on our own control host: 0 requests after fetch, Feed, open. |
| D3 | The message view loads nothing from the network (S8). | Same as the S8 check: 0 requests. |
| D4 | Hero images: only from hosts not recognized as tracking, without referrer and without cookies, at most **once per image URL and device**, afterwards from the local cache. Setting "Load images in cards" on/off; off = fallback cards. Default: see question F1. | Control host with hero: exactly 1 request over 3 app starts, no Referer header. |
| D5 | No link prefetching: CTA and tracking links are only opened on tap, no link preview. | Control host as CTA target: 0 requests without a tap. |
| D6 | Only the `gmail.readonly` scope. The app changes nothing in Gmail (no read status, no labels). | Check the sign-in scope list; test message stays unread in Gmail after opening. |
| D7 | Credentials (tokens) only in the system's secure storage (Keychain / Keystore). | Code review + file search in app storage. |
| D8 | No mail content, codes, senders or subjects in logs, crash reports or the measurement export. | Test run with control strings in messages; search logs, crash report, export: 0 hits. |
| D9 | No third-party analytics, ads or crash SDK. Crash reports only via TestFlight / Play Console. | Check the dependency list. |
| D10 | The mail cache is not included in iCloud/Google backups **[D, reversible]**. | Check the backup exclusion in the build. |
| D11 | Clipboard only on explicit "Copy". | Test run: clipboard stays unchanged without a tap. |
| D12 | Sign out (S2) and delete data (S3) remove all mail content from the device. | After S3: database and image cache empty. |
| D13 | Wording on tracking is always "can see whether you open", never "sees". Consent is always a trace with a caveat, never proof; missing trace = "not found". (Applies from Prio 3; texts are fixed already.) | Text search in the code for "sees whether" ("sieht, ob"). |
| D14 | Gmail data only for display in the app, no sharing, no advertising (Google's "Limited Use" rules; prerequisite for later verification). | Covered by D1, D8, D9. |
| D15 | The parser returns `None` instead of guessing; the UI then shows nothing instead of a claim. | Fixtures with missing fields: card without invented values. |

---

## 6. Risks, assumptions, open questions

### Risks
- **R1 – 7-day sign-in in testing mode.** In Google's testing mode, access for external test users expires after 7 days. Testers have to sign in again weekly (S14). This pushes K11 down. A reliable fix only comes with verification (R2); a possible way out without it: status "In production" unverified, not confirmed for restricted scopes (ARCHITECTURE §7, question 2 there). *(adjusted 2026-12-07: aligned with the architecture)*
- **R2 – Verification costs money.** `gmail.readonly` is a restricted scope: publishing requires Google's review including a security assessment (CASA) by an assessor, annually, with costs. Without it maily stays at 100 test users. Only affects the time after the beta.
- **R3 – Accuracy is optimistic.** 139/143 was tuned on the same messages. Other people's mailboxes (other languages, brands, platforms) will score worse. K1 on fresh mail is the only honest number.
- **R4 – The parser moves.** The parser is Python today; the app needs it on the device. Every difference between the old and new version is an invisible bug. Acceptance: same results on `fixtures/` and on Duc's labeled messages (checked locally only).
- **R5 – Codes arrive too late.** Without background fetch, maily is second choice for login codes (S5). If testers experience this as a bug, trust in all of Everyday drops.
- **R6 – Hero images reveal opens.** Without a server, every device loads the image itself; the brand sees IP and time, which amounts to something like an open. The cache from the project rules ("once per campaign") only works per device without a server.
- **R7 – Personal mail misdetected.** A private message as a card in the Feed would be embarrassing; an automated message wrongly treated as "personal" is missing entirely. The review round also asks "Personal".
- **R8 – App review.** External TestFlight testers need a beta review by Apple; Gmail sign-in and the "app not verified" warning may trigger questions.

### Assumptions
- A1: Testers use Gmail as their main mailbox and read on their phone.
- A2: Two views without an inbox are understood without explanation beyond onboarding.
- A3: A 30-day first fetch is enough for a full first Feed (14 days) and Everyday.
- A4: Gmail's authentication result (DKIM passed according to mx.google.com, domain matches the sender) is sufficient as a check before one-click unsubscribe. *(adjusted 2026-12-07: see S12)*

### Decided, reversible (without asking)
30/90/14-day windows · personal mail hidden · correction applies per sender address, code takes precedence · polling every 20 s only while Everyday is open · attachments only as name + "Open in Gmail" · mail cache without backup · UI German only · crash reports only via TestFlight/Play Console · measurements only via manual export · one-click unsubscribe only with DKIM pass and a confirmation dialog.

### Open questions for Duc
- **F1 (taste + privacy): Load hero images by default?** On = livelier Feed, but every brand sees one image request per device (R6). Off = calmer, more private, the Feed consists almost only of fallback and text cards. Recommendation: on, with a toggle and one sentence of explanation in Settings. *(adjusted 2026-12-07: until you decide, the toggle is built with default **off**)*
- **F2 (money + accounts): Beta platforms.** iOS only (Apple developer account $99/year, TestFlight), Android only (Google Play $25 one-time, internal testing) or both? Depends on the phones of the 20 testers.
- **F3 (legal): Privacy policy and tester agreement.** Even without a server, the beta needs a privacy policy (App Store, Google consent screen) and a short agreement with testers (beta, no liability, measurements voluntary). Write it ourselves or have it reviewed?
