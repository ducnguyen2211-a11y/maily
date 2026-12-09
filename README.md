# maily

[![tests](https://github.com/ducnguyen2211-a11y/maily/actions/workflows/tests.yml/badge.svg)](https://github.com/ducnguyen2211-a11y/maily/actions/workflows/tests.yml)

**Newsletters as a feed, not an inbox.** A rule-based parser that turns marketing and newsletter emails from Gmail into brand cards, keeps codes and receipts apart, and shows what each sender can track. Personal side project, runs locally on my own inbox only. **[Live demo →](https://ducnguyen2211-a11y.github.io/maily/demo/)**

**Product docs:** [PRD](docs/en/PRD.md) · [Architecture](docs/en/ARCHITECTURE.md) · [Roadmap](ROADMAP.md) · [How I work: a product team of AI agents](docs/en/HOW-I-WORK.md) · [Decisions](docs/en/DECISIONS.md)

<a href="https://ducnguyen2211-a11y.github.io/maily/demo/"><img src="docs/en/img/demo.gif" width="300" alt="maily demo: Feed, Everyday, Following and brand detail (invented emails)"></a>

<p>
  <img src="screenshots/feed.jpg" width="230" alt="Feed: one card per brand, brand colour as accent">
  <img src="screenshots/alltag.jpg" width="230" alt="Everyday tab: orders, receipts, to-dos">
  <img src="screenshots/marke.jpg" width="230" alt="Brand detail: consent trace and tracking">
</p>

<sub>The demo prototype rendering the invented test emails. UI copy is German.</sub>

## Problem

Newsletters I actually signed up for drown between login codes, receipts and promotions. The inbox treats them all the same: one list, an unread counter, no end. Meanwhile I can't easily answer basic questions: who am I subscribed to, since when, how much do they send, and can they see whether I open it?

## Users

Me first. Gmail read access is a *restricted scope*: serving other people requires Google's security assessment. So the deliberate first user is a single account, processed on the device, read-only.

## Key decisions

| Decision | Trade-off |
|---|---|
| **Two views instead of an inbox:** *Feed* (newsletters, promotions) and *Everyday* (codes, orders, receipts). No unread count; the feed ends ("That's it for today"). | Loses the familiar "everything in one place". Wins calm and a clear split between reading and doing. |
| **One question decides the type:** *does the content concern only you?* Yes → transactional (Everyday). Same for everyone → information or promotion (Feed). | Merged a separate "notification" class after it proved too close to "information" to label consistently. Simpler, but legal notices (terms, privacy, price changes) now sit in the feed. |
| **When unsure, put it in Everyday.** | A missed login code is worse than one extra card in the wrong tab. |
| **Rules before ML, no LLM call per email.** | Rules are cheap, explainable and run offline. Accuracy has a ceiling; a small classifier is planned only once the app collects correction labels ("belongs in Feed / Everyday" button already in the prototype). |
| **"Following" is derived from Gmail, not a sign-up system:** senders with an unsubscribe header, mails per week, read share, first seen. | No brand cooperation needed. Numbers only cover the fetched window, so "since" is shown only when the first mail clearly falls inside it. |
| **Consent shown as a trace, never as proof:** double opt-in mail with date, the footer sentence quoted verbatim, otherwise "not found". | Honest, but often empty (see results), so empty states are mandatory. |
| **Tracking transparency without tracking:** count pixels and tracked links per brand, wording "*can* see whether you open". Pixels and tracking links are never loaded. | Some hero images can't be shown when they're served from a tracking host. |
| **Calm cards, brand colour only as accent** (avatar, numbers). First drafts gave every card the brand's full colour. | Full colour made brands instantly recognisable but the feed loud and hard to scan; neutral cards read like a tool you trust. |
| **One-click unsubscribe** via `List-Unsubscribe-Post` (RFC 8058), else open the link. | |

## Result

All numbers come from real emails from my inbox; the mails themselves stay local and are never committed.

**Fresh held-out measurement (latest, Dec 2026).** 181 real emails the rules had never seen, labelled blind by three different models (majority vote; no model saw the others' labels or the parser output). Split by **sender domain** (`sha1(domain) % 2`, 50 domains), so that mails from the same sender domain never sit in both halves (one brand sending from several domains can still leak across); numbers below are from the held-out half only (n = 86), with 95 % Wilson intervals, produced by [`ml/eval.py`](ml/eval.py).

| | Rules alone | + "when in doubt, Everyday" rule |
|---|---|---|
| Feed/Everyday right | 61/86 = 70.9 % (60.6–79.5) | **72/86 = 83.7 % (74.5–90.0)** |
| Everyday mail shown in the Feed (the costly error) | 25/68 = 36.8 % | **10/68 = 14.7 % (8.2–25.0)** |
| Feed mail moved to Everyday | 0/18 | 4/18 |

An earlier version of this table split by file name and showed 86.5 %. Splitting by sender is stricter: with a file-name split, several mails of one template land in both halves, and rules tuned on one half look better on the other than they are. A second rule tuned on the development half (weak Feed evidence and no unsubscribe header → Everyday) improved only 1 of 89 test mails for exactly that reason and was not shipped.

- The first measurement (below) was optimistic: rules tuned on a small set dropped to 71 % on fresh mail. Errors sat almost entirely in low/mid confidence (high confidence: 0 errors in 22 on the test half).
- The fix is one cheap rule, not a model: *low confidence and no `List-Unsubscribe` header → Everyday*, because a missed login code costs more than an extra card.
- Caveats: the set was selected without unsubscribe words, so it is transaction-heavy (only 18 Feed emails in the test half); the rule was chosen while looking at an earlier test half, so the 83.7 % may be slightly optimistic; with 50 sender domains the halves are small. It is clearly **below the 90 % exit criterion** in the [roadmap](ROADMAP.md#exit-criterion-for-the-beta), so the classifier question stays open.

**First measurement** (`parser/measure.py`, hand-labelled):

- **Feed/Everyday split, first measurement:** 28 real emails split into a development and a test half; rules were written on the first half. On the test half the split was right for **13 of 14**, on a second batch of 18 emails **15 of 18**. Caveat: a few code-detection fixes had already been made on test emails by then, so these are indicative, not clean.
- **Since then both sets fed more rule fixes**, so current figures are optimistic: three-class type accuracy 86 % and 78 %; every prediction marked *high confidence* was correct (15 of 15), the rest would go to a fallback.
- **Code detection:** 1 false positive in 46 real emails (a customer number read as a code). **Hero image:** 9 of 10 found, no false hits.
- **How often signals exist at all** (26 bulk emails across both sets): unsubscribe header 17, tracking pixel 16, consent trace 5, consent sentence in the footer 2. The consent view will mostly show "not found", which is why it was designed for empty states first.
- **End to end:** 139 emails from four weeks of my own inbox fetched via the Gmail API, parsed and rendered in the prototype.

`fixtures/` holds 19 invented emails that test the mechanics only. 19 of 19 there proves nothing about real mail.

## Learnings

- **A metric you tuned on is no longer a test.** Every fix after the first run used up part of the test data; the README says so instead of reporting the best-looking number.
- **Measure how often a signal occurs before designing a screen around it.** The consent screen in the sketch looked great with full data; real mail rarely has it.
- **One crisp question beats a long category list.** "Does this concern only you?" settled most labelling arguments.
- **Banners lie about intent.** A news briefing with a "50 % off subscription" banner is still news; offers now count fully only in subject or preview text.

## Try it

**[Live demo](https://ducnguyen2211-a11y.github.io/maily/demo/)** (invented emails, no real data; source in [`demo/index.html`](demo/index.html)). Mark a card with "Gehört in Alltag / Feed" to see the correction flow.

**On your own mail** (Python 3.11+, a Google Cloud OAuth desktop client in `credentials.json`, scope `gmail.readonly`):

```
pip install -r requirements.txt
python -I parser/fetch_eml.py mails_api "newer_than:28d -in:sent"
python -X utf8 -I parser/build_cards.py mails_api
```

Opens nothing as read (`format=raw`). Output (`mails_api/`) is git-ignored.

**Measure against your own labels:**

```
python -I parser/measure.py FOLDER labels.csv        # columns: datei,typ,hero,preheader,code[,pixel,einwilligung,fusszeile,oneclick]
python -X utf8 -I parser/test_build_cards.py
```

## Structure

```
parser/cardparser.py    email (HTML + text) -> card: brand, title, teaser, hero, CTA, accent colour, offer, expiry, code, type, confidence
parser/signals.py       unsubscribe headers, tracking, footer consent sentence, opt-in mail, SPF/DKIM/DMARC
parser/measure.py       accuracy + signal frequency against a labels CSV
parser/fetch_eml.py     Gmail API, read-only, local
parser/build_cards.py   cards -> clickable prototype (data embedded, stays in the ignored mail folder)
prototyp/template.html  prototype UI without data
fixtures/               19 invented emails + labels, golden files (Python = TypeScript reference), leak-test mails
ml/eval.py              held-out evaluation: fixed split, Wilson intervals, per-confidence errors, swappable predictor
mcp/                    local read-only MCP server (parse_email, classify, measure); path sandbox, Everyday mail returned as classification only
skizzen/                early design sketches (invented brands)
screenshots/            demo screenshots
```

## Not built (on purpose)

No server, no multi-user mode, no brand integration, no AI call per email. Next step is a React Native app on top of the cards: specified in the [PRD](docs/en/PRD.md), planned in the [roadmap](ROADMAP.md), built by AI agents ticket by ticket ([how](docs/en/HOW-I-WORK.md)).
