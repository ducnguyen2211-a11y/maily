# How I work on maily

I'm a product lead, and I run maily the way I'd run a product team, except that most of the team is AI coding agents. I write the product spec, decide what only a person should decide, and hold every piece of work to an acceptance criterion. The agents plan, build, test and review.

This page shows the process. The planning itself (tickets, board) lives in a private repo, because tickets sit close to my real inbox data. The documents it runs on are public: [PRD](PRD.md), [Architecture](ARCHITECTURE.md), [Roadmap](../../ROADMAP.md).

## The flow

```
PRD ─► Architecture ─► cross-review ─► tickets on the board ─► agent builds in its own worktree ─► tests ─► review agent ─► merge ─► "Done"
```

1. **PRD** ([PRD.md](PRD.md)): problem, users, non-goals, 11 success criteria with target values, 16 user stories with Given/When/Then acceptance, 15 testable privacy rules, risks and open questions.
2. **Architecture** ([ARCHITECTURE.md](ARCHITECTURE.md)): how the app is built, and the work split into 17 work packages in five waves.
3. **Cross-review**: a second model reads PRD and architecture against each other before any ticket exists. Changes that came out of this are marked in the documents with their date ("adjusted 2026-12-07").
4. **Tickets** on a GitHub Projects board, one per work package, all in one template (below).
5. **Build**: one agent per ticket, each in its own git worktree and branch, touching only the files its ticket lists. Packages without dependencies run in parallel (up to six in wave B).
6. **Review**: a review agent running a different model from the builder reads every diff before merge: bugs, drift from the ticket, private data.
7. **Merge and done**, only when the Definition of Done holds.

## Who decides what

| Who | Decides |
|---|---|
| **Me** | Taste and design, money, my own accounts (Google, Apple, GitHub), anything legal, anything irreversible |
| **Main agent session** | Splits work into tickets, starts build agents, checks their reports against the acceptance criterion, keeps board and docs current |
| **Build agents** | Everything inside their ticket. Other choices are made by agents and marked *decided, reversible* in the docs |
| **Review agent** | Whether a diff is ready to merge |

Questions that need me go to a board column **Waiting for Duc**, each phrased so I can answer it in one click or one comment. Right now there are six, for example *"v1 for me only, or straight to 20 testers?"* (it decides privacy policy, Apple beta review and platform).

Agents have no memory between sessions. What isn't written in `docs/`, the ticket or the project rules doesn't exist for them. That is why the documents are this detailed.

## The board

Columns: **Backlog → Ready → In progress → Review → Done**, plus **Waiting for Duc**. *Ready* means all predecessors are done and files and acceptance are clear.

![maily board on GitHub Projects](img/board.png)

<sub>Private board, screenshot. Ticket titles are in German.</sub>

## Ticket template

```
Goal:          one sentence
Files:         touch only these
Predecessors:  work package numbers
Acceptance:    testable, with a number from a run after the change
Tests:         which are new, which must stay green
Not:           what explicitly does not belong here
```

The *Not* line matters as much as the goal. Agents are eager; a ticket that says "port the parser, do not improve the rules" keeps a port a port.

## Definition of Done

1. The acceptance criterion is met, with evidence (a number, screenshot or test output) in the report.
2. Tests green.
3. The review agent has no open critical finding.
4. No content from real emails in the diff (scanned before every commit).
5. Docs updated if a decision changed.

## How quality is measured

| Level | What |
|---|---|
| Golden tests | The Python reference parser and the TypeScript port must produce the same card, field for field |
| Unit tests | Rules and app logic (feed window, code expiry, storage) |
| Leak test | Email view and hero images load nothing from the network, checked against a control host |
| Device | Sign-in, fetch, restart, airplane mode, with screenshots |
| Measurement | Feed/Everyday accuracy on fresh emails that were never used to write rules |

One rule runs through all of it: **a metric you tuned on is no longer a test.** Rules are written on one half of the labelled emails and reported on the other, and the README says when a number is optimistic.

## Privacy in the process, not just the product

- Real emails never enter the repo, tickets, diffs or reports. Only invented test mails do (`fixtures/`).
- The public repo is the shop window (README, demo, code, docs). Planning stays private.
- The app has no server and no AI calls on email content; the PRD turns this into 15 rules, each with a check.
