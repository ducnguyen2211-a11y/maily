# Decision log

Product and technical decisions behind maily, with the trade-off behind each one. A later decision replaces an earlier one. Replaced decisions stay listed, so the reasoning stays visible.

**Who decides.** I decide when a question involves money, my own accounts, taste, legal matters or something irreversible. The agents decide everything else and mark it *decided, reversible*: they may change it without asking me when measurements argue against it. See [how I work](HOW-I-WORK.md).

## Product

| Date | Decision | Why | Trade-off accepted |
|---|---|---|---|
| Dec 2026 | Two views instead of an inbox: **Feed** (newsletters and ads as cards) and **Everyday** (codes, orders, receipts, notices) | Newsletters are something you browse; codes and receipts are something you need. An inbox mixes the two. | People must learn a model without an inbox |
| Dec 2026 | No unread count; the feed has an end ("That's it for today") | Unread counters turn reading into a chore | No "inbox zero" feeling |
| 2026-12-05 | One guiding question decides the type: *Is this content only about you?* Yes means Everyday. When in doubt, Everyday. The separate "Notification" type was dropped. | One test that anyone can apply beats a fourth category that blurs the line | Some edge cases land in Everyday when the Feed would fit better |
| 2026-12-07 | Personal platform notices (comment, mention, weekly recap, new sign-in) move from Feed to Everyday | They pass the "only about you" test | The Feed gets quieter |
| 2026-12-07 | Cards are white; the brand colour appears only as an accent (logo circle, discount, weekly bar). Before that, cards were filled with the brand colour. | Full-colour cards looked loud and unprofessional (my call) | Less brand recognition at a glance |
| 2026-12-07 | With images off, an email with a picture becomes a plain text card, with no placeholder area | A placeholder pretends there is something to see (my call) | A plainer feed while images are off |
| 2026-12-07 | The large discount number appears only next to a discount word ("off", "Rabatt"), not for every percentage | A percentage alone is not always a discount (my call) | Some real discounts show smaller |
| 2026-12-07 | Codes in Everyday are separate cards, not stacked | A code you need now must not hide behind another (my call) | A longer Everyday list |
| 2026-12-07 | "Belongs in Feed / Everyday" is a small visible link on every card; a correction applies to the sender address. A detected one-time code still goes to Everyday | A wrong sort must be fixable in one tap (my call) | One more line per card |
| 2026-12-07 | In Everyday, receipts come before orders | Decided by the agents, reversible | – |
| Dec 2026 | No follower counts, no public brand profiles, no brand integration | Nothing should exist that only works once brands join in | No business model via brands for now |
| Dec 2026 | Consent is shown as a **trace**, never as proof: confirmation email with date, the footer sentence quoted word for word, and "not found" when there is none | The app can only show what the emails contain; only the brand can prove the exact wording | Empty states everywhere until the signal frequency is known |
| Dec 2026 | Tracking wording: a brand "**can see** whether you open", never "sees" | The pixel proves the possibility, not the act | Less dramatic copy |
| Dec 2026 | Not in v1: mute, "Following", brand detail, deadlines, order status, attachment download, background fetch, push notifications, other providers than Gmail | Feed and Everyday must prove themselves first | A thinner v1 |

## Privacy and architecture

| Date | Decision | Why | Trade-off accepted |
|---|---|---|---|
| Dec 2026 | No server: only my own account, local and read-only (`gmail.readonly`) | Reading Gmail is a restricted scope; serving other users requires Google's security assessment (CASA) | No multi-user mode, no background fetch |
| Dec 2026 | No AI call per email: rules first, then perhaps a small classifier, with AI only as a fallback for low confidence | Mail content must not leave the device, and the cost per email must stay at zero | Rule quality has to be earned and measured |
| Dec 2026 | Tracking pixels and tracking links are never loaded | Loading them would report an "open" to the brand | Some emails look incomplete |
| Dec 2026 | Hero images are cached once per campaign | Each load is visible to the brand | Without a server, the cache only works per device (risk R6) |
| 2026-12-07 | No background fetch. A code that arrives while maily is closed appears after opening it; while Everyday is open, maily checks every 20 s | There is no honest way to fetch in the background without a server | maily does not replace Gmail's notification for login codes; onboarding says so |
| Dec 2026 | One-click unsubscribe (RFC 8058) only with DKIM pass and a confirmation dialog | Unsubscribing on behalf of a spoofed sender would be harmful | Some senders fall back to the unsubscribe link |
| 2026-12-07 | Email view: the email's HTML is rebuilt from an allow list with its own tokenizer, with a content security policy as a second layer | An email is untrusted input; one layer alone can fail. Tested with about 13,800 attack cases: with the CSP in place, 0 network requests leave the view | Two layers to maintain |
| 2026-12-07 | Sync state lives in the cache, not in user data | Clearing the cache must never lose corrections | A full re-sync after the cache is cleared |
| 2026-12-07 | A web preview (react-native-web) exists only for design review on my PC and is not in the iOS bundle | I build on Windows without a Mac; every native change is a cloud build | Two render paths to keep apart |
| 2026-12-07 | Agents never open real emails; measurements on real email are run only by the main session | Real mail content must never reach a ticket, a diff or a report | Slower measurement loop |
| 2026-12-07 | Personal emails stay visible (in Everyday) until a rule for them is measured on the held-out half | Hiding mail by an untested rule is worse than showing too much | Personal mail may appear as a card in Everyday for now |

## Measurement

| Date | Decision | Why | Trade-off accepted |
|---|---|---|---|
| Dec 2026 | Measure before building: phase 0 runs the parser on hand-labelled real emails before any app exists | An app built on a parser that does not work is wasted | Weeks without anything to show |
| Dec 2026 | Rules are developed on one half of the labelled emails; numbers are reported only on the other half | Otherwise the rules are tuned to the test | Fewer emails to learn from |
| Dec 2026 | Always report **how often** a signal occurs, not just accuracy | A screen for consent traces only works if the traces exist | Some planned screens may be cut |
| Dec 2026 | Invented fixtures test mechanics only; 100 % on them proves nothing | Real quality only shows on real email | Two test sets to maintain |
| Dec 2026 | Gmail's own categories (Promotions etc.) are a comparison value, never the decision | They are not error-free | Own rules for everything |
| 2026-12-07 | Fresh evaluation set labelled blind by three models (majority), not by me | Labelling 181 emails by hand is slow, and the rules were already tuned on my hand-labelled sets | Model labels can share blind spots; disagreements are resolved by majority, not checked by me |
| 2026-12-07 | "When in doubt, Everyday": low confidence and no `List-Unsubscribe` header → transactional | On fresh mail 31 % of Everyday emails landed in the Feed, almost all at low/mid confidence; the rule cuts that to 11 % on the held-out half (15 % with the stricter sender split, 2026-12-09) | 4 of 18 Feed emails move to Everyday |
| 2026-12-09 | Evaluation split by sender domain instead of file name | Mails from one template landed in both halves, so rules tuned on the development half looked better on the test half (a second rule gained 5 errors on dev, 1 on test) | Fewer, larger groups: halves vary more in size and mix. Published figure dropped from 86.5 % to 83.7 % |
| 2026-12-07 | Classifier deferred, not dropped | The cheap rule fixed most low-confidence errors; mid confidence (9 of 32 wrong) is the next lever | Still below the 90 % exit criterion |
| 2026-12-07 | MCP server returns Everyday emails as classification only, URLs without query or fragment | A first review showed codes with spaces and reset tokens leaking through string redaction | Less detail for agents; the guarantee still depends on the type being right |
| Dec 2026 | Exit criterion: if Feed/Everyday accuracy on fresh email stays below 90 %, or a login code lands in the Feed after two correction rounds, no more testers until the classifier question is settled | A clear stop rule beats hoping | The beta may stop early |

## Waiting for my decision

| # | Question | Options | Default until decided |
|---|---|---|---|
| 1 | Test device and Apple account | **Decided 2026-12-07: iPhone**, reusing the Apple developer account from OmniGoat | – |
| 2 | One-time Google setup | **Done 2026-12-07:** iOS client created | – |
| 3 | Google consent screen | Switch to "In production" (unverified) after WP 0 to avoid signing in again every week | Testing mode |
| 4 | Hero images | On by default (livelier feed; each brand sees one image fetch per device) or off (calmer, more private) | Off, with a switch |
| 5 | Who uses v1 | Only me, or 20 testers straight away (this decides privacy policy, Apple beta review, encryption and platform) | – |
| 6 | Python parser | Retire it once the TypeScript port is proven identical, or keep it as the reference | Kept |

Source: the private working docs (PRD, architecture, plan), translated and condensed.
