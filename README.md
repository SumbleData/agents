# Sumble Skills

Open, self-contained **Agent Skills** that turn [Sumble](https://sumble.com)'s
account intelligence — org charts, tech stacks, hiring signals, funding — into
working GTM tools you build by talking to a coding agent.

## The bigger goal

Most GTM data sits in a dashboard nobody acts on. The goal of this repo is the
opposite: give RevOps, marketing, and sales teams **skills they can run inside
the coding agent they already use** (Claude Code, OpenAI Codex, or Cursor) to
build their *own* models — account scores, lead scores, whitespace lists —
calibrated to their ICP and their closed-won deals, in an afternoon.

The scoring skills produce a **self-contained, zero-dependency Python + HTML/JS
app** you run locally and tune with sliders, plus a **portable config + scorer**
you can lift into a warehouse or CRM to run at scale. No black box: every signal
deep-links back to the people, teams, and jobs behind it, and the scoring math
is fully documented so a data team can re-implement it anywhere.

These skills follow the cross-tool [Agent Skills](https://agentskills.io)
standard — the **same folder works in all three tools**; only where you put it
and how you trigger it differ.

## Skills available today

| Skill | What it does | Guide |
|---|---|---|
| [`sumble-mcp`](skills/sumble-mcp) | Use the **Sumble MCP** itself. Gives agents the tool sequencing, query rules, workflow patterns, and credit guardrails for account research, prospecting, and list-building. | [MCP docs](https://docs.sumble.com/api/mcp) |
| [`sumble-account-brief`](skills/sumble-account-brief) | A **Sumble × {your company}** brief for your account list, built for whoever runs it. Reads your company and ICP from your Sumble profile, scores every account with sliders set from that ICP plus the Sumble score, deep-dives the top 10 (why anything, why now, why you, initiatives and owners, financials, teams to reach, org chart, contacts), lists upcoming events your accounts are at, and enriches inbound emails. Every fact links back to sumble.com. | — |
| [`sumble-account-research`](skills/sumble-account-research) | Two modes, picked in one question up front: **deep dive on a specific account**, or **help me prioritize across my accounts**. Then it runs to a finished deliverable without interrupting you — loading your company profile, pulling internal context (call notes, pipeline stage, existing business, goals), rebuilding the account's Sumble overview (tech, teams, people, headcount, hiring signals, ICP fit), and recommending the team to land or expand into plus the buying group to reach. Delivers outreach sequences, an account plan, a deck, or call prep. | — |
| [`sumble-account-scoring`](skills/sumble-account-scoring) | Score **your own accounts** *and* find **net-new whitespace** — one skill, pick the objective. Interviews you about your ICP, calibrates weights against your closed-won customers, builds a tunable scoring app + portable scorer, and in whitespace mode ranks Sumble's universe by your ICP minus the accounts you already own (subsidiaries of existing accounts flagged land-and-expand). | [Part 1 — the method](skills/sumble-account-scoring/articles/01-account-score-should-tell-a-rep-what-to-do.md) · [Part 2 — build it](skills/sumble-account-scoring/articles/02-build-an-account-score-you-can-prospect-from.md) |
| [`sumble-crm-cleaning`](skills/sumble-crm-cleaning) | Clean **your CRM** against Sumble's org graph. Matches every account to a Sumble organization, surfaces duplicate accounts (same org, two records) and missing or conflicting parent/subsidiary links, and builds a review app where you accept/reject each finding and export the change list. | [The article](skills/sumble-crm-cleaning/articles/01-clean-your-crm-against-the-org-graph.md) |
| [`sumble-people-scoring`](skills/sumble-people-scoring) 🚧 | Score **people / leads** — both the contacts already in your CRM and the people you've never met at your target accounts. One ranked list per account drives outbound, lead routing, lead prioritization, and campaign audiences; emits a production scorer for an enriched CRM. | [The method & use cases](skills/sumble-people-scoring/articles/01-people-scoring-use-cases.md) |
| [`sumble-direct-mail-audience`](skills/sumble-direct-mail-audience) | Build a **direct-mail audience near company offices** in a local Marimo app. Resolves companies and people with Sumble, researches additional offices with Parallel, verifies and geocodes addresses, filters by persona, seniority, and radius, and exports office and audience CSVs. | [Setup](skills/sumble-direct-mail-audience) |
| [`sumble-territory-planning`](skills/sumble-territory-planning) | Plan and rebalance **territories**. Companion to account scoring: takes your account strength, your CRM ownership, and per-rep×account activity (calendar, call recorders, CRM email) and shows how evenly the books are split, which accounts nobody is working, which sit in the wrong segment, which are unallocated or owned twice — then proposes owner changes you accept or reject and export as an `actions.csv`. | [The article](skills/sumble-territory-planning/articles/01-balance-territories-on-value-not-account-counts.md) |

A common workflow: tune a model on your accounts with **sumble-account-scoring**,
run it in whitespace mode to surface net-new companies, prioritize the
individual contacts with **sumble-people-scoring**, and use
**sumble-territory-planning** to check the right reps are actually on the
accounts that scored well.

> 🚧 **`sumble-people-scoring` is still being refined** — the method article is
> written and the skill is usable end-to-end; the step-by-step build guide is
> coming. `sumble-account-scoring` is stable.

### See it in action

Each skill ships a real, runnable example under `examples/`.

**▶ Account scoring — live demo: https://account-scoring-demo.sumble.com/**

[`examples/account-scoring`](examples/account-scoring)
is a real, runnable app the account-scoring skill produced — `python app.py`,
drag sliders, click through. The account universe is real public companies; the
"gold" (customer) flags in it are **fictitious and illustrative**, not anyone's
real customer list.

**▶ CRM cleaning — live demo: https://crm-cleaning-demo.sumble.com/**

[`examples/crm-cleaning`](examples/crm-cleaning) is the
CRM-cleaning skill run against Sumble's own Salesforce — `python3 app.py`, then
review real duplicate clusters and hierarchy gaps (owner names and customer
flags are fictitious, opportunity counts removed).

## What you need

- One of: **Claude Code**, **OpenAI Codex CLI**, **Cursor**, or **Grok Build**.
- A **Sumble account with API access** — sign up at [sumble.com](https://sumble.com), then grab your key at [sumble.com/account](https://sumble.com/account).
- The **Sumble MCP server** for skills that call it — [docs.sumble.com/api/mcp](https://docs.sumble.com/api/mcp). The direct-mail skill calls the public API directly and does not require MCP.
- A **Parallel API key** for the direct-mail skill.
- **Python 3.10+** to run the generated app (the app itself needs nothing else — no `pip install`).
- The direct-mail skill uses [uv](https://docs.astral.sh/uv/) to create an isolated Python 3.13 environment and install its locked Marimo dependencies.

## Install

### Claude plugins

Claude installs every skill in this repo as a plugin, straight from the repo, so
you never download anything. In Claude Desktop, web, mobile, or Cowork, open
**Customize > Plugins > Personal**, press **+**, choose **Add marketplace > Add
from a repository**, and enter:

```
SumbleData/agents
```

Install the plugins you want, then open the marketplace's **...** menu and turn
on **Sync**, so later changes to a skill reach you without a reinstall.

Claude Code does the same from the terminal:

```bash
claude plugin marketplace add SumbleData/agents
claude plugin install sumble-account-research@sumble
```

The plugin ids are the skill names: `sumble-account-research@sumble`,
`sumble-account-scoring@sumble`, `sumble-crm-cleaning@sumble`,
`sumble-direct-mail-audience@sumble`, `sumble-mcp@sumble`,
`sumble-people-scoring@sumble`, `sumble-territory-planning@sumble`.

### Grok Build

Grok Build installs this whole repo as one plugin named `sumble`, listed in the
[xAI plugin marketplace](https://github.com/xai-org/plugin-marketplace). The
plugin brings all seven skills (each one is a slash command, for example
`/sumble-mcp`) and configures the Sumble MCP server.

Inside Grok Build, type `/marketplace`, select **sumble**, and press `i`. Or
from the terminal:

```bash
grok plugin install sumble --trust
```

To install straight from this repo at an exact commit (no marketplace needed):

```bash
grok plugin install SumbleData/agents@<full commit sha> --trust
```

Then open `/mcps`, select **sumble**, press `i`, and sign in with your Sumble
account in the browser. `--trust` is what activates the MCP server; without it
Grok installs the files but leaves the server blocked.

### `npx skills`

Run one command for the skill you want. The `skills` CLI detects supported
agents and installs into the agent you choose.

```bash
npx skills add SumbleData/agents --skill sumble-mcp
npx skills add SumbleData/agents --skill sumble-account-scoring
npx skills add SumbleData/agents --skill sumble-people-scoring
npx skills add SumbleData/agents --skill sumble-direct-mail-audience
npx skills add SumbleData/agents --skill sumble-territory-planning
```

To install globally for a specific agent without prompts, add `-g -a <agent>
-y`:

```bash
npx skills add SumbleData/agents --skill sumble-mcp -g -a codex -y
npx skills add SumbleData/agents --skill sumble-account-scoring -g -a claude-code -y
```

List or install the whole repo:

```bash
npx skills add SumbleData/agents --list
npx skills add SumbleData/agents --skill '*'
```

Direct GitHub path installs also work if you want each skill to have its own
URL-shaped command:

```bash
npx skills add https://github.com/SumbleData/agents/tree/main/skills/sumble-mcp
npx skills add https://github.com/SumbleData/agents/tree/main/skills/sumble-account-scoring
npx skills add https://github.com/SumbleData/agents/tree/main/skills/sumble-people-scoring
```

Start a new agent session after installing. In Codex, ask it to *"use the
sumble-account-scoring skill"* or *"use the sumble-mcp skill."* In Claude Code,
run `/sumble-account-scoring`, `/sumble-people-scoring`,
`/sumble-direct-mail-audience`, or `/sumble-mcp`.

> Connect the Sumble MCP once per tool — see [docs.sumble.com/api/mcp](https://docs.sumble.com/api/mcp).
> Each skill's own `README.md` has a step-by-step, no-experience-needed walkthrough.

### Direct zip download

`sumble-account-research` is also published as a standalone zip, rebuilt
automatically on every push to `main` (see
`.github/workflows/build-skill-zips.yml`):

- [sumble-account-research.zip](https://github.com/SumbleData/agents/releases/download/skill-zips/sumble-account-research.zip)

## How a skill runs

The agent walks you through a short, scripted interview (your company, your ICP,
your account list), pulls the right Sumble data, calibrates against your
closed-won accounts, and writes the app at `account_scoring/<your-company>/`
(or `people_scoring/…`). Then:

```bash
cd account_scoring/<your-company>
python app.py        # open http://localhost:8001 — drag sliders, rankings update live
```

To score a much larger list once weights are tuned, hand the generated
`*-weights.json` to the included portable scorer (`score_accounts.py` /
`score_leads.py`) — it runs anywhere with Python and a Sumble API key.

The direct-mail skill follows a narrower setup flow. It copies a committed Marimo app, helps you
save the Sumble and Parallel keys to `.env`, installs the locked environment with `uv`, and returns
the local notebook URL. Campaign inputs and CSV downloads stay inside Marimo.

## Learn the method

Each skill's written guide lives in an `articles/` folder next to the skill
itself.

The thinking behind the account-scoring skill (whitespace included) is a
two-part series in
[`skills/sumble-account-scoring/articles/`](skills/sumble-account-scoring/articles):

1. [An account score should tell a rep what to do — not just rank accounts](skills/sumble-account-scoring/articles/01-account-score-should-tell-a-rep-what-to-do.md)
2. [Build an account score you can prospect from — in an afternoon](skills/sumble-account-scoring/articles/02-build-an-account-score-you-can-prospect-from.md) *(includes the full scoring math and whitespace)*

The CRM-cleaning method is written up in
[`skills/sumble-crm-cleaning/articles/`](skills/sumble-crm-cleaning/articles):

1. [Clean your CRM against an org graph](skills/sumble-crm-cleaning/articles/01-clean-your-crm-against-the-org-graph.md)

The people-scoring method and its use cases live in
[`skills/sumble-people-scoring/articles/`](skills/sumble-people-scoring/articles):

1. [Your lead score only ranks people who already found you](skills/sumble-people-scoring/articles/01-people-scoring-use-cases.md) *(the method, plus the use-case catalog: outbound, routing, prioritization, campaigns, multi-threading, events, job-change plays)*

The territory-planning method is written up in
[`skills/sumble-territory-planning/articles/`](skills/sumble-territory-planning/articles):

1. [Balance territories on account value](skills/sumble-territory-planning/articles/01-balance-territories-on-value-not-account-counts.md)

## Network endpoints and credentials

Everything these skills talk to, and the credential each one needs. Nothing
here reads `~/.ssh`, unrelated `.env` entries, or sends telemetry, and the repo
ships no hooks.

| Endpoint | Used by | Credential | Where it comes from |
|---|---|---|---|
| `https://mcp.sumble.com` | The MCP server in `.mcp.json`; the `sumble-mcp` and `sumble-account-research` skills | OAuth sign-in with your Sumble account | Your MCP client's browser flow; the client stores the token (Grok Build: `~/.grok/mcp_credentials.json`) |
| `https://api.sumble.com` | The `_build/` scripts and portable scorers in account scoring, CRM cleaning, people scoring and territory planning; the direct-mail app | Sumble API key from [sumble.com/account](https://sumble.com/account), sent as `Authorization: Bearer` | `SUMBLE_API_KEY`, or `--env-file`, or a key file (`SUMBLE_API_KEY_FILE`, else `~/.config/sumble/api_key`, mode 0600), else a terminal prompt that saves to that file. `--key-cmd` runs a command you supply (for example a password manager) and uses its output as the key. `SUMBLE_API_BASE` (`SUMBLE_API_BASE_URL` for direct mail) points the scripts at another host; leave it unset. |
| `https://api.parallel.ai` | Direct mail (required); account scoring's optional whitespace filter with `--provider parallel` | Parallel API key | `PARALLEL_API_KEY` |
| `https://api.anthropic.com`, `https://api.openai.com`, `https://generativelanguage.googleapis.com`, `https://api.exa.ai` | Account scoring's optional whitespace filter only, one provider chosen with `--provider` | That provider's API key | `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `EXA_API_KEY` |
| `https://geocoding.geo.census.gov` | Direct mail, to geocode office addresses | None | |
| PyPI, through `uv sync --locked` | Direct mail only; versions pinned in `uv.lock` | None | |

The generated apps listen on localhost only (port 8001, 8002 or 2718; `PORT`
overrides it). The account-scoring and territory-planning apps accept optional
`BASIC_AUTH_USER` and `BASIC_AUTH_PASS` for when you host one for a team.

Sumble's [privacy policy](https://sumble.com/privacy) and
[terms of service](https://sumble.com/terms-of-service) cover the data these
endpoints return. Questions: [support@sumble.com](mailto:support@sumble.com).

## License

MIT — see [LICENSE](LICENSE).
