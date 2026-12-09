# maily roadmap

Last updated 2026-12-07 (evening). What gets built and why: [PRD](docs/en/PRD.md). How: [Architecture](docs/en/ARCHITECTURE.md). How the work runs: [How I work](docs/en/HOW-I-WORK.md).

## Now / Next / Later

| | Phase | Status |
|---|---|---|
| ✅ | **0 · Measurement.** Rule-based parser, measured on hand-labelled real emails before building any app | Done. Results in the [README](README.md#result) |
| ✅ | **1 · Gmail, local.** Read-only OAuth for my own account, emails through the parser, cards as JSON, clickable prototype | Done. 139 emails from four weeks of my inbox, end to end |
| 🔨 **Now** | **2 · App (Expo / React Native).** Feed and Everyday on the device, no server, 16 user stories | Waves A and B mostly done, wave C in progress (below). The app code lives in a private repo |
| **Next** | **3 · "Following" and brand detail,** derived from Gmail: who I'm subscribed to, how much they send, consent trace, tracking | Only after the beta shows how often the signals exist at all |
| ✅ | **Eval harness and MCP server.** Held-out evaluation with Wilson intervals ([`ml/eval.py`](ml/eval.py)); local read-only MCP server ([`mcp/`](mcp/)) | Done 2026-12-07. Feed/Everyday 83.7 % on 86 fresh held-out emails (split by sender), below the 90 % exit criterion |
| **Later** | **4 · Open.** Small classifier from user corrections, multi-user operation (Google verification), other providers | Depends on beta numbers |

## Phase 2 in waves

Each work package (WP) is a ticket with goal, files, predecessors, acceptance, tests and an explicit "not".

| Wave | Work packages | Runs in parallel | Status |
|---|---|---|---|
| A | WP 0 sign-in spike · WP 1 scaffold · WP 2 golden generator (Python) | 3 agents | WP 1 and WP 2 done (built, reviewed, merged). WP 0 built and reviewed; device registration blocked by an Apple sign-in error in the EAS CLI |
| B | WP 2b "personal email" rule (Python) · WP 3 parser port to TypeScript · WP 4 storage · WP 5 Gmail and sign-in · WP 6 Feed and Everyday UI on demo data · WP 8a sanitising | up to 6 agents | WP 3, 4, 6 and 8a done. The TypeScript port matches the Python parser field for field on 188 of 189 real emails. WP 5 waits with WP 0. New: WP 2c, parser bugs the port inherited, in progress |
| C | WP 7 sync · WP 8b email view · WP 9 hero images | 1–3 | WP 8b and WP 9 in progress, plus a design round |
| D | WP 10 corrections · WP 11 unsubscribe and settings · WP 12 review round, counters, export | 2 | Backlog |
| E | WP 13 privacy acceptance (leak test on a release build) · WP 14 measurement run | – | Backlog, then one week of daily use |

## Waiting for a decision (mine)

Every question here is mine because it involves money, my own accounts, taste, legal or something irreversible. Everything else is decided by the agents and marked *decided, reversible*.

1. ~~Test device~~ Decided: iPhone.
2. ~~Google iOS client~~ Done.
3. After WP 0, switch the Google consent screen to "In production" (unverified) to avoid weekly re-sign-in?
4. Hero images in cards on or off by default? (Built with "off" until decided.)
5. v1 for me only, or straight to 20 testers? (Decides privacy policy, Apple beta review, encryption and platform.)
6. May the Python parser be retired once the TypeScript port is proven identical?

## Not in v1, on purpose

Mute a brand · "Following" · brand detail · deadline detection · order status · attachment download · background fetch and push notifications · other providers than Gmail. The [PRD](docs/en/PRD.md) ranks them and says why.

## Exit criterion for the beta

If Feed/Everyday accuracy on fresh emails stays below 90 %, or a login code lands in the Feed after two correction rounds, no more testers: the classifier question comes first.
