---
name: sumble-account-brief
description: "Build a Sumble × {your company} account brief: one shareable HTML page with four tabs, built for whoever runs it. Reads the runner's company and ICP from their Sumble company profile, pulls their account list from Sumble, and scores every account with slider levers set from that ICP (ICP fit) and the Sumble score (timing). Deep-dives the top 10 accounts with why anything, why now and why {company}, active initiatives and owners, financials, the teams to reach tied to each initiative, an org chart and contacts. Adds upcoming events where list accounts sponsor or speak, and an inbound tab that enriches an email into person, account, score, initiatives and who to reach. Every fact links back to its page on sumble.com. Use for 'build my account brief', 'Sumble brief for my accounts', 'score my list and deep dive the top 10', or 'refresh my brief'."
---

# Sumble account brief

Builds one self-contained HTML page: **Sumble × {company}**, where {company} is the
company of whoever runs the skill. Four tabs:

1. **Account scoring**: every account on their list, ranked with levers built from
   *their* ICP, plus the Sumble score as the timing signal.
2. **Deep dives**: the top 10 net-new accounts, each with Overview (why anything, why
   now, why {company}, active initiatives and owners), Financials, Doors & teams, Org
   chart, and Contacts & outreach.
3. **Events**: upcoming events where accounts on the list sponsor, speak or attend.
4. **Inbound enrichment**: paste an email, get the person, account, score, active
   initiatives, routing and recommended people to reach out to.

Every number, name and claim on the page carries a sumble.com link the reader can
hover. **No fact goes on the page without a URL from a Sumble tool response.**

Write to the user in plain language. Keep updates to one line each.

## Requirements

- **Sumble MCP.** If it isn't connected, stop and point the user to
  https://docs.sumble.com/api/mcp, then ask them to re-run the skill.
- **Python 3** (stdlib only) to run `scripts/brief.py`.
- **A Sumble API key** for lists over 50 accounts (see Step 4). Optional below that.

`{skill_dir}` is this folder. Work in `sumble_brief/{company-slug}/` under the
current directory (`{work}` below). Run every script with `python3` and absolute
paths, one simple command per shell call: no `cd`, `&&`, pipes or redirection.

## Step 1: Who is running this

Call these two in parallel (both free):

- `GetAccountInformation` → the runner's email.
- `GetMyCompanyProfile` → their company name and ICP.

The company name is `data.company_name`. If `data` is null, call `GetCompanyProfile`
with the email's domain and use its `company_name`; failing that, title-case the
domain. This name fills the header **Sumble × {company}** and the "Why {company}"
column. A Sumble employee gets a header that just says "Sumble".

Save the profile to `{work}/profile.json`. Keep only `data.company_name`,
`data.overview`, `data.products`, `data.sales_plays`, `data.technologies` (`slug`,
`name`, `tier`, `tech_category`), `data.job_functions` and `data.projects`, wrapped
as `{"data": {...}}`.

If the profile has no technologies, job functions or projects, tell the user in one
line that scoring falls back to the Sumble score until they set an ICP at
https://sumble.com/account/alert-prompts, and carry on.

## Step 2: Turn their ICP into scoring levers

```bash
python3 {skill_dir}/scripts/brief.py plan --profile {work}/profile.json --out {work}/plan.json
```

This builds the enrichment request from their ICP:

| Lever | Category | From the profile |
|---|---|---|
| Competitor in stack | ICP fit | technologies tagged legacy or modern competitor |
| Complementary tech | ICP fit | every other listed technology |
| Buyer personas | ICP fit | key job functions (people count) |
| ICP projects | ICP fit | key projects (job posts) |
| Sumble score | Timing | `sumble_score` for their ICP |
| Persona hiring (90 days) | Timing | job posts for the key job functions |
| Project momentum (90 days) | Timing | job posts naming the key projects |
| Recent funding | Timing | last round within 12 or 24 months |

Show the user their ICP filters in one short list (competitors, complementary tech,
personas, projects) so they can see what the levers score against.

If a later call fails with 400 on a job function or project name, check it with
`LookupJobTitles` or `LookupProjects`, remove the bad value from the profile file,
and re-run `plan`.

## Step 3: Pick the account list

Call `ListOrganizationLists`. Default to the `group` list (their territory synced
from CRM). If there is none, or there are several plausible user lists, ask once
which list to use, showing each list's name and size. The user can also paste
accounts instead; save them with `CreateOrganizationList` + `AddOrganizationsToList`
only if they agree.

Cost check: accounts × `credits_per_account_estimate` (printed by `plan`, about 24).
If the total is over 500 credits, state it and wait for a yes before Step 4.

## Step 4: Score the list

**Preferred (any size): the REST fetch.** One paged call, results go to a file, not
into the chat.

1. Check for a saved key: `python3 {skill_dir}/scripts/brief.py set-key`. If it
   reports a saved key, move on. If not, tell the user their key is at
   https://sumble.com/account and ask them to run that same command themselves
   (prefix with `!` in Claude Code) so the key never appears in the chat.
2. Fetch:
   ```bash
   python3 {skill_dir}/scripts/brief.py fetch --plan {work}/plan.json --list-id {list_id} --out {work}/enrich.json
   ```
   If it fails with `HTTP 401`, the key is wrong or expired: ask the user to run
   `set-key --force`.

**Fallback (50 accounts or fewer, no key):** call `GetOrganizationList` for
`account_status`, then `FindMatchAndEnrichOrganizations` in batches of 25 ids with
`attributes` and `entities` exactly as `plan` printed them. Save each response to
`{work}/enrich-N.json`. To keep the files small, drop every null field, but keep
each entity's metric value **and** its `*_url` field: those URLs are the sources.
Save the list response (just `list_info` and each org's `id` + `account_status`) to
`{work}/list.json`.

Then score:

```bash
python3 {skill_dir}/scripts/brief.py score --profile {work}/profile.json --plan {work}/plan.json --enrich {work}/enrich.json --list-id {list_id} --list-name "{list name}" --email {email} --out {work}/brief.json
```

(Fallback: pass `--list {work}/list.json` and every `enrich-N.json` after
`--enrich`.) It prints the company name, tier cutoffs and the top 10 net-new
accounts for Step 5. Existing customers are penalized, not removed.

## Step 5: Deep-dive the top 10

Budget about 80 to 120 credits per account. State the total before starting.
For each account `id` from Step 4, gather (run independent calls in parallel):

| Call | Feeds |
|---|---|
| `GetOrganizationSignals(organization_id)` | why now, recent activity, people who just moved |
| `FindMatchAndEnrichJobs` with `organization_ids=[id]`, query on their ICP projects or technologies `AND hiring_period EQ '6mo'`, attributes `posted_date`, `projects`, `teams`, limit 8 | active initiatives (the `projects[].goal` text), evidence, team |
| `FindMatchAndEnrichTeams` with `organization_ids=[id]`, query on their key job functions or technologies `AND hiring_period EQ '6mo'`, attributes `jobs_count`, `related_people` 2 per team with `job_title`, limit 4 | doors & teams |
| `SearchPeople` with `organization_ids=[id]`, a one-sentence description of their buyer personas, attributes `job_title`, `job_level`, limit 8 | org chart, contacts, initiative owners |
| `FindMatchAndEnrichOrganizations` for the one id with `total_employees`, `revenue`, `revenue_status`, `revenue_sources` | financials (skip quietly on a 402: revenue needs a paid plan) |

Optional, when the org chart is thin: `FindMatchAndEnrichPeople` with the top 2
people's `person_id` and `related_people: {"direction": ["managers"]}`.

Write `{work}/deep/{slug}.json` per account following
`references/data-contract.md`. Rules:

- **Why anything**: what keeps hurting if they change nothing, from job-post text,
  team size or stack sprawl.
- **Why now**: dated changes from the last 6 months (signals, new leaders, new
  postings).
- **Why {company}**: where the runner's product meets something the account already
  runs or is building. Use the profile's `products` and `sales_plays` for the
  {company} side and a Sumble fact for the account side.
- **Initiatives**: one per distinct project goal. Owner = the most senior matching
  person from `SearchPeople`, or `null` if none is credible.
- **Doors & teams**: 3 teams, best first, each tied to one initiative by name.
- **Org chart**: one root, 5 to 9 people, roles `Buyer`, `Champion`, `Influencer`
  where they fit. Set `orgNote` to say reporting lines are inferred.
- Every item carries `src.url` copied from the tool response (`sumble_url`,
  `*_url`, `source_data_url`). If you have no URL for a claim, drop the claim.

## Step 6: Events

Call `SearchEvents` with `filter: {"account_list_ids": [list_id], "period":
"upcoming"}`, `limit` 25. Keep events where a sponsor or speaker belongs to an
account on the list (`organization.organization_lists` includes the list). Write
`{work}/events.json`: name, date, city, type, `url` (the event `sumble_url`), and
per account its name, role (sponsor tier, speaker count), people count and a `src`.
Add a one-line `play` per event grounded in the scoring tier (customer reference,
tier A meeting, and so on).

## Step 7: Inbound

The page matches any email whose domain belongs to an account on the list, with no
extra calls. To recognize specific people, write `{work}/inbound.json` with
`{"people": {"email": {name, title, dept, seniority, started, pid, url}}}`. Don't
reveal emails just for this (10 credits each); use ones the user gives you.

**Follow-up: "enrich name@company.com".** Call `FindMatchAndEnrichPeople` with
`people: [{"email": ...}]` (20 credits when it resolves) and attributes
`job_title`, `job_function`, `job_level`, `current_employer`. Add the person to
`inbound.json`. If their company isn't on the list, add it with
`FindMatchAndEnrichOrganizations` and re-run Step 4. Then rebuild and republish.

## Step 8: Build and publish

```bash
python3 {skill_dir}/scripts/brief.py build --brief {work}/brief.json --deep-dir {work}/deep --events {work}/events.json --inbound {work}/inbound.json --out {work}/sumble-brief.html
```

Leave out `--events` or `--inbound` if you skipped them. Fix every `warning:` line
the build prints (each one is a claim without a source) and rebuild.

Publish, in this order of preference:

1. **Claude with the Artifact tool**: publish `{work}/sumble-brief.html` as an
   artifact and give the link.
2. **Share inside Sumble**: `StartHtmlPageUpload`. Suggest slug `{company-slug}-brief`
   and the runner's email domain as the audience, get the user's OK on both, then
   run the curl command it returns.
3. **Otherwise**: give the absolute path to open in a browser.

Close with three lines: the link, how many accounts were scored and how many deep
dives were built, and credits used.

## Refresh

"Refresh my brief": re-run Steps 4 and 8 with the same `{work}` folder. Deep dives
and events are kept. Re-run Step 5 only for accounts that newly entered the top 10.

## Page conventions

The template (`assets/brief-template.html`) already follows Sumble's brand: white
page, Sumble greens, no eyebrow labels. Don't edit it per run; all content goes
through `brief.json`. `assets/example-brief.json` builds a fully filled example
(`example: true` adds an "Example data" label and generated placeholder deep dives).
