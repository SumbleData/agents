#!/usr/bin/env python3
"""Sumble account brief: turn Sumble MCP responses into the brief page.

Three subcommands, stdlib only:

  plan   GetMyCompanyProfile response -> the enrichment request (attributes +
         entities) that scores accounts against THIS user's ICP.
  score  profile + organization list + enrichment responses -> brief.json
         (company name, ICP filters, scoring levers, ranked accounts).
  build  brief.json (+ deep dives, events, inbound) -> one self-contained HTML.

Every input is a JSON file holding a Sumble MCP response exactly as returned.
"""

from __future__ import annotations

import argparse
import getpass
import os
import time
import urllib.error
import urllib.request
import datetime as dt
import json
import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL_DIR / "assets" / "brief-template.html"
PLACEHOLDER = "/*__BRIEF_DATA__*/null"
API_URL = "https://api.sumble.com/v6/organizations"
# Same key locations every Sumble skill uses, so a key saved once works for all.
KEY_FILE = Path.home() / ".config" / "sumble" / "api_key"

COMPETITOR_CATS = {"legacy_competitors", "modern_competitors"}
TAG_LABELS = {
    "is_public_company": "Public company",
    "is_venture_backed": "Venture-backed",
    "is_private_equity_owned": "PE-owned",
    "is_global_2000": "Global 2000",
    "is_ai_native": "AI-native",
}
FREE_MAIL = [
    "gmail.com",
    "yahoo.com",
    "outlook.com",
    "hotmail.com",
    "icloud.com",
    "aol.com",
    "proton.me",
    "protonmail.com",
    "live.com",
    "me.com",
]


def load(path: str):
    with open(path) as f:
        return json.load(f)


def q(values):
    """Quote values for an advanced-query IN clause."""
    return ", ".join("'" + str(v).replace("'", "\\'") + "'" for v in values)


def profile_data(profile: dict) -> dict:
    return (profile or {}).get("data") or {}


def icp_parts(profile: dict) -> dict:
    d = profile_data(profile)
    techs = d.get("technologies") or []
    competitors = [t for t in techs if t.get("tech_category") in COMPETITOR_CATS]
    stack = [t for t in techs if t not in competitors]
    jf = d.get("job_functions") or {}
    personas = [x["name"] for x in (jf.get("key") or [])] or [
        x["name"] for x in (jf.get("other") or [])
    ][:5]
    pj = d.get("projects") or {}
    projects = (pj.get("key") or []) or (pj.get("other") or [])[:5]
    return {
        "company": d.get("company_name"),
        "overview": d.get("overview") or "",
        "competitors": competitors,
        "stack": stack,
        "personas": personas,
        "projects": projects,
    }


# ---------------------------------------------------------------- plan
def cmd_plan(a):
    parts = icp_parts(load(a.profile))
    since = (dt.date.fromisoformat(a.today) - dt.timedelta(days=90)).isoformat()
    entities, signals = [], []

    def add(key, label, desc, category, page, term, metric, since_date=None):
        e = {"type": "advanced_query", "term": term, "metrics": [metric]}
        if since_date:
            e["since"] = since_date
        entities.append(e)
        signals.append(
            {
                "key": key,
                "label": label,
                "desc": desc,
                "category": category,
                "page": page,
                "term": term,
                "metric": metric,
                "since": since_date,
            }
        )

    if parts["competitors"]:
        names = ", ".join(t["name"] for t in parts["competitors"][:6])
        add(
            "competitors",
            "Competitor in stack",
            f"Job posts mentioning {names}",
            "icp",
            "techs",
            f"technology IN ({q(t['slug'] for t in parts['competitors'])})",
            "job_post_count",
        )
    if parts["stack"]:
        names = ", ".join(t["name"] for t in parts["stack"][:6])
        add(
            "stack",
            "Complementary tech",
            f"Job posts mentioning {names}",
            "icp",
            "techs",
            f"technology IN ({q(t['slug'] for t in parts['stack'])})",
            "job_post_count",
        )
    if parts["personas"]:
        names = ", ".join(parts["personas"])
        add(
            "personas",
            "Buyer personas",
            f"People in {names}",
            "icp",
            "people",
            f"job_function IN ({q(parts['personas'])})",
            "people_count",
        )
        add(
            "persona_hiring",
            "Persona hiring (90 days)",
            f"Job posts for {names} in the last 90 days",
            "timing",
            "jobs",
            f"job_function IN ({q(parts['personas'])})",
            "job_post_count",
            since,
        )
    if parts["projects"]:
        names = ", ".join(p["name"] for p in parts["projects"])
        add(
            "projects",
            "ICP projects",
            f"Job posts naming {names}",
            "icp",
            "jobs",
            f"project IN ({q(p['slug'] for p in parts['projects'])})",
            "job_post_count",
        )
        add(
            "project_momentum",
            "Project momentum (90 days)",
            f"Job posts naming {names} in the last 90 days",
            "timing",
            "jobs",
            f"project IN ({q(p['slug'] for p in parts['projects'])})",
            "job_post_count",
            since,
        )

    plan = {
        "since": since,
        "attributes": [
            "industry",
            "employee_count",
            "headquarters_country",
            "sumble_score",
            "sumble_fit",
            "sumble_rank",
            "tags",
            "funding_last_round_type",
            "funding_last_round_date",
            "funding_last_round_raised",
            "funding_total_raised",
            "funding_valuation",
        ],
        "entities": entities,
        "signals": signals,
        "credits_per_account": 12
        + sum(len(e["metrics"]) for e in entities)
        + len(entities),
    }
    Path(a.out).write_text(json.dumps(plan, indent=1))
    print(
        json.dumps(
            {
                "entities": entities,
                "attributes": plan["attributes"],
                "credits_per_account_estimate": plan["credits_per_account"],
            },
            indent=1,
        )
    )


# ---------------------------------------------------------------- api key + fetch
def resolve_key() -> str | None:
    if os.environ.get("SUMBLE_API_KEY"):
        return os.environ["SUMBLE_API_KEY"].strip()
    for p in [KEY_FILE, Path(os.environ.get("TMPDIR", "/nonexistent")) / "sumble_api_key"]:
        if p.exists() and p.read_text().strip():
            return p.read_text().strip()
    return None


def cmd_set_key(a: argparse.Namespace) -> None:
    if resolve_key() and not a.force:
        print("A Sumble API key is already saved. Nothing to do.")
        return
    print("Get your key at https://sumble.com/account (Account, then API key).")
    key = getpass.getpass("Paste it here (hidden): ").strip()
    if not key:
        sys.exit("No key entered.")
    KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    KEY_FILE.write_text(key + "\n")
    KEY_FILE.chmod(0o600)
    print(f"Saved to {KEY_FILE}")


def post(key: str, body: dict) -> dict:
    data = json.dumps(body).encode()
    for attempt in range(6):
        req = urllib.request.Request(API_URL, data=data, method="POST")
        req.add_header("Authorization", f"Bearer {key}")
        req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:400]
            if e.code in (429, 500, 502, 503, 504) and attempt < 5:
                time.sleep(2**attempt)
                continue
            raise RuntimeError(f"HTTP {e.code}: {detail}") from e
        except (urllib.error.URLError, TimeoutError, OSError):
            if attempt < 5:
                time.sleep(2**attempt)
                continue
            raise
    raise RuntimeError("exhausted retries")


def cmd_fetch(a: argparse.Namespace) -> None:
    key = resolve_key()
    if not key:
        sys.exit("No Sumble API key found. Run: python3 brief.py set-key")
    plan = load(a.plan)
    attrs = ["id", "slug", "name", "url", "sumble_url", *plan["attributes"]]
    with_status = [*attrs, "account_status"]
    rows: list[dict] = []
    offset, page = 0, 200
    use = with_status
    while True:
        body = {
            "filter": {"query": f"organizations_list EQ '{a.list_id}'"},
            "select": {"attributes": use, "entities": plan["entities"]},
            "limit": page,
            "offset": offset,
        }
        try:
            resp = post(key, body)
        except RuntimeError as e:
            if use is with_status and "403" in str(e):
                print("No CRM seat linked: skipping account_status.", file=sys.stderr)
                use = attrs
                continue
            sys.exit(str(e))
        got = resp.get("organizations") or []
        rows.extend(got)
        total = resp.get("total") or len(rows)
        print(f"[fetch] {len(rows)}/{total} accounts", file=sys.stderr)
        if len(got) < page or len(rows) >= total or (a.max and len(rows) >= a.max):
            break
        offset += page
    if a.max:
        rows = rows[: a.max]
    Path(a.out).write_text(json.dumps({"organizations": rows, "list_id": a.list_id}))
    print(json.dumps({"out": a.out, "accounts": len(rows)}))


# ---------------------------------------------------------------- score
def percentiles(values: list) -> list:
    """0-100 rank of each value among the positive values; 0 stays 0."""
    pos = sorted(v for v in values if v and v > 0)
    n = len(pos)
    out = []
    for v in values:
        if not v or v <= 0 or not n:
            out.append(0)
            continue
        less = sum(1 for x in pos if x < v)
        eq = sum(1 for x in pos if x == v)
        out.append(round(100 * (less + 0.5 * eq) / n))
    return out


def host(url: str | None) -> str:
    if not url:
        return ""
    h = re.sub(r"^https?://", "", url).split("/")[0].lower()
    return h[4:] if h.startswith("www.") else h


def months_since(date_s: str | None, today: dt.date) -> float | None:
    if not date_s:
        return None
    try:
        d = dt.date.fromisoformat(date_s[:10])
    except ValueError:
        return None
    return (today - d).days / 30.4


def round_label(t: str | None) -> str:
    if not t:
        return ""
    return t.replace("_", " ").title().replace("Ipo", "IPO")


def cmd_score(a):
    today = dt.date.fromisoformat(a.today)
    profile = load(a.profile)
    parts = icp_parts(profile)
    plan = load(a.plan)
    lst = load(a.list) if a.list else {}
    list_orgs = {o["id"]: o for o in lst.get("organizations", [])}
    rows = []
    for path in a.enrich:
        rows.extend(load(path).get("organizations", []))

    company = a.company or parts["company"] or a.email.split("@")[-1].split(".")[0].title()

    accounts, sig = [], plan["signals"]
    for r in rows:
        at = r.get("attributes") or {}
        if not at.get("id"):
            continue
        lo = list_orgs.get(at["id"], {})
        ents = r.get("entities") or []
        acc = {
            "id": at["id"],
            "name": at.get("name") or lo.get("name"),
            "slug": at.get("slug") or lo.get("slug"),
            "domain": host(at.get("url") or lo.get("url")),
            "industry": at.get("industry") or "",
            "employees": at.get("employee_count") or lo.get("employee_count") or 0,
            "hq": at.get("headquarters_country") or "",
            "owner": "",
            "crmUrl": lo.get("crm_url"),
            "sumbleUrl": lo.get("sumble_url") or at.get("sumble_url"),
            "tags": [],
            "tagSrc": {},
            "counts": {},
            "rawSrc": {},
            "_sumble": at,
        }
        org_url = (
            f"https://sumble.com/orgs/{acc['slug']}" if acc["slug"] else acc["sumbleUrl"]
        )
        for i, s in enumerate(sig):
            e = ents[i] if i < len(ents) else {}
            val = e.get(s["metric"])
            acc["counts"][s["key"]] = val or 0
            noun = "people" if s["metric"] == "people_count" else "job posts"
            acc["rawSrc"][s["key"]] = {
                "url": e.get(s["metric"] + "_url") or org_url,
                "detail": f"{val or 0} {noun}: {s['desc']}",
            }
        # attribute-driven signals
        acc["counts"]["sumble_score"] = at.get("sumble_score") or 0
        fit = at.get("sumble_fit")
        acc["rawSrc"]["sumble_score"] = {
            "url": org_url,
            "detail": f"Sumble score {at.get('sumble_score') or 0} for {company}'s ICP"
            + (f" ({fit} fit, rank {at.get('sumble_rank')})" if fit else ""),
        }
        m = months_since(at.get("funding_last_round_date"), today)
        acc["counts"]["funding"] = (
            100 if m is not None and m <= 12 else 50 if m is not None and m <= 24 else 0
        )
        acc["rawSrc"]["funding"] = {
            "url": org_url,
            "detail": (
                f"{round_label(at.get('funding_last_round_type'))} "
                f"on {at.get('funding_last_round_date')}"
                if at.get("funding_last_round_date")
                else "No funding round on record"
            ),
        }
        # tags
        if (lo.get("account_status") or at.get("account_status")) == "customer":
            acc["tags"].append("Existing customer")
            acc["tagSrc"]["Existing customer"] = {
                "url": lo.get("crm_url") or org_url,
                "detail": "Marked as a customer in your CRM",
            }
        if acc["counts"].get("competitors"):
            acc["tags"].append("Competitor in stack")
            acc["tagSrc"]["Competitor in stack"] = acc["rawSrc"]["competitors"]
        if fit == "Great":
            acc["tags"].append("Great Sumble fit")
            acc["tagSrc"]["Great Sumble fit"] = acc["rawSrc"]["sumble_score"]
        if m is not None and m <= 12:
            acc["tags"].append("Recent funding")
            acc["tagSrc"]["Recent funding"] = acc["rawSrc"]["funding"]
        for t in at.get("tags") or []:
            if t in TAG_LABELS:
                acc["tags"].append(TAG_LABELS[t])
                acc["tagSrc"][TAG_LABELS[t]] = {
                    "url": org_url,
                    "detail": f"Sumble org tag: {t}",
                }
        # financials available without another call
        acc["fin"] = {
            k: v
            for k, v in {
                "employees": acc["employees"] or None,
                "lastRound": round_label(at.get("funding_last_round_type")) or None,
                "lastAmount": at.get("funding_last_round_raised"),
                "lastDate": at.get("funding_last_round_date"),
                "totalRaised": at.get("funding_total_raised"),
                "valuation": at.get("funding_valuation"),
                "ownership": "Public"
                if "is_public_company" in (at.get("tags") or [])
                else ("Private" if at.get("tags") else None),
            }.items()
            if v is not None
        }
        accounts.append(acc)

    # raw 0-100 scores
    for s in sig:
        pcts = percentiles([x["counts"][s["key"]] for x in accounts])
        for x, p in zip(accounts, pcts):
            x.setdefault("raw", {})[s["key"]] = p
    for x in accounts:
        x["raw"]["sumble_score"] = round(x["counts"]["sumble_score"])
        x["raw"]["funding"] = x["counts"]["funding"]

    icp_sigs = [s for s in sig if s["category"] == "icp"]
    tim_sigs = [s for s in sig if s["category"] == "timing"]
    W_ICP = {"stack": 30, "competitors": 30, "personas": 25, "projects": 15}
    W_TIM = {"persona_hiring": 25, "project_momentum": 15}

    def lever(s: dict, w: int) -> dict:
        return {
            "key": s["key"],
            "page": s["page"],
            "label": s["label"],
            "weight": w,
            "desc": s["desc"],
        }

    categories = [
        {
            "key": "icp",
            "label": "ICP fit",
            "weight": 50,
            "signals": [lever(s, W_ICP.get(s["key"], 20)) for s in icp_sigs],
        },
        {
            "key": "timing",
            "label": "Timing (Sumble score)",
            "weight": 50,
            "signals": [
                {
                    "key": "sumble_score",
                    "page": "overview",
                    "label": "Sumble score",
                    "weight": 50,
                    "desc": f"Sumble's account score for {company}'s ICP",
                },
                *[lever(s, W_TIM.get(s["key"], 20)) for s in tim_sigs],
                {
                    "key": "funding",
                    "page": "signals",
                    "label": "Recent funding",
                    "weight": 10,
                    "desc": "Funding round in the last 12 months (100) or 24 months (50)",
                },
            ],
        },
    ]
    if not categories[0]["signals"]:  # no ICP configured: lean on the Sumble score
        categories = categories[1:]
        categories[0]["weight"] = 100

    # tier cutoffs at the 80th / 50th percentile of the default score
    def default_score(x):
        tot = 0
        cw = sum(c["weight"] for c in categories) or 1
        for c in categories:
            sw = sum(s["weight"] for s in c["signals"]) or 1
            tot += (
                sum(x["raw"].get(s["key"], 0) * s["weight"] / sw for s in c["signals"])
                * c["weight"]
                / cw
            )
        if "Existing customer" in x["tags"]:
            tot *= 0.4
        return tot

    ds = sorted((default_score(x) for x in accounts), reverse=True)

    def pick(frac: float) -> int:
        return round(ds[min(len(ds) - 1, int(len(ds) * frac))]) if ds else 50

    tiers = {"A": max(pick(0.2), 1), "B": max(min(pick(0.5), pick(0.2) - 1), 0)}

    groups = []
    if parts["competitors"]:
        groups.append(
            {"label": "Competitors", "items": [t["name"] for t in parts["competitors"]]}
        )
    if parts["stack"]:
        groups.append(
            {"label": "Complementary tech", "items": [t["name"] for t in parts["stack"]]}
        )
    if parts["personas"]:
        groups.append({"label": "Buyer personas", "items": parts["personas"]})
    if parts["projects"]:
        groups.append(
            {"label": "Projects", "items": [p["name"] for p in parts["projects"]]}
        )
    overview = parts["overview"].split(". ")
    summary = ". ".join(overview[:2]).strip()
    if summary and not summary.endswith("."):
        summary += "."

    for x in accounts:
        x.pop("_sumble", None)
        x.pop("counts", None)

    brief = {
        "customer": company,
        "preparedFor": f"Prepared for {a.email}",
        "date": a.today,
        "example": False,
        "list": {
            "id": lst.get("list_info", {}).get("id") or a.list_id,
            "name": lst.get("list_info", {}).get("name") or a.list_name,
            "url": lst.get("list_info", {}).get("url")
            or (f"https://sumble.com/account-lists/{a.list_id}" if a.list_id else None),
        },
        "icp": {
            "summary": summary or f"Accounts scored against {company}'s ICP in Sumble.",
            "source": f"From {company}'s Sumble company profile",
            "editUrl": "https://sumble.com/account/alert-prompts",
            "groups": groups,
        },
        "scoring": {
            "tiers": tiers,
            "categories": categories,
            "attributes": [
                {"tag": "Existing customer", "amt": -60},
                {"tag": "Competitor in stack", "amt": 15},
                {"tag": "Great Sumble fit", "amt": 10},
            ],
        },
        "accounts": accounts,
        "events": [],
        "inbound": {
            "people": {},
            "examples": [],
            "freeMail": FREE_MAIL,
            "routing": {
                "A": "Account owner · call within 1 business hour",
                "B": "SDR · personalized sequence, same day",
                "C": "Nurture · marketing track, re-score in 30 days",
                "customer": "Account manager · expansion conversation",
                "unknown": "SDR triage · enrich and score manually",
            },
        },
    }
    Path(a.out).write_text(json.dumps(brief, indent=1))
    ranked = sorted(accounts, key=default_score, reverse=True)
    top = [x for x in ranked if "Existing customer" not in x["tags"]][: a.top]
    print(
        json.dumps(
            {
                "customer": company,
                "accounts": len(accounts),
                "tiers": tiers,
                "top_for_deep_dives": [
                    {"id": x["id"], "name": x["name"], "slug": x["slug"]} for x in top
                ],
            },
            indent=1,
        )
    )


# ---------------------------------------------------------------- build
def cmd_build(a):
    brief = load(a.brief)
    if a.deep_dir:
        by_slug = {x.get("slug"): x for x in brief["accounts"]}
        by_id = {x.get("id"): x for x in brief["accounts"]}
        for p in sorted(Path(a.deep_dir).glob("*.json")):
            d = load(str(p))
            acc = by_id.get(d.get("id")) or by_slug.get(d.get("slug") or p.stem)
            if not acc:
                print(f"warning: {p.name} matches no account in the brief", file=sys.stderr)
                continue
            deep = d.get("deep", d)
            fin = {**acc.get("fin", {}), **deep.get("fin", {})}
            deep["fin"] = fin
            acc["deep"] = deep
            for e, person in (d.get("inboundPeople") or {}).items():
                brief["inbound"]["people"][e.lower()] = person
    if a.events:
        brief["events"] = load(a.events)
    if a.inbound:
        extra = load(a.inbound)
        brief["inbound"]["people"].update(
            {k.lower(): v for k, v in extra.get("people", {}).items()}
        )
        if extra.get("examples"):
            brief["inbound"]["examples"] = extra["examples"]
    problems = validate(brief)
    for msg in problems:
        print("warning:", msg, file=sys.stderr)
    data = json.dumps(brief, separators=(",", ":")).replace("</", "<\\/")
    html = TEMPLATE.read_text()
    assert PLACEHOLDER in html, "template is missing the data placeholder"
    title = (
        "Sumble"
        if brief["customer"].lower() == "sumble"
        else f"Sumble × {brief['customer']}"
    )
    html = html.replace(PLACEHOLDER, data, 1).replace(
        "<title>Sumble Account Brief</title>", f"<title>{title}</title>", 1
    )
    Path(a.out).write_text(html)
    deep_n = sum(1 for x in brief["accounts"] if x.get("deep"))
    print(
        json.dumps(
            {
                "out": a.out,
                "bytes": len(html),
                "accounts": len(brief["accounts"]),
                "deep_dives": deep_n,
                "events": len(brief.get("events", [])),
                "warnings": len(problems),
            }
        )
    )


def validate(brief: dict) -> list[str]:
    out = []
    if brief.get("example"):
        return out
    for acc in brief["accounts"]:
        d = acc.get("deep")
        if not d:
            continue
        for sec in ("whyAnything", "whyNow", "whyUs", "timeline"):
            for it in d.get(sec, []):
                if not (it.get("src") or {}).get("url"):
                    out.append(
                        f"{acc['name']}: a {sec} item has no src.url "
                        f"({it.get('t', '')[:50]})"
                    )
        for i in d.get("initiatives", []):
            if not (i.get("src") or {}).get("url"):
                out.append(f"{acc['name']}: initiative '{i.get('name')}' has no src.url")

        def walk(n):
            if n and not n.get("url"):
                out.append(f"{acc['name']}: org chart person '{n.get('name')}' has no url")
            for c in (n or {}).get("children", []):
                walk(c)

        walk(d.get("org"))
    for ev in brief.get("events", []):
        if not ev.get("url"):
            out.append(f"event '{ev.get('name')}' has no url")
    return out


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    today = dt.date.today().isoformat()

    s = sub.add_parser("plan", help="ICP -> enrichment request")
    s.add_argument("--profile", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--today", default=today)
    s.set_defaults(fn=cmd_plan)

    s = sub.add_parser("set-key", help="save your Sumble API key (hidden input)")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_set_key)

    s = sub.add_parser("fetch", help="score inputs for every account on a list (REST)")
    s.add_argument("--plan", required=True)
    s.add_argument("--list-id", required=True, type=int)
    s.add_argument("--max", type=int, default=0, help="stop after N accounts (0 = all)")
    s.add_argument("--out", required=True)
    s.set_defaults(fn=cmd_fetch)

    s = sub.add_parser("score", help="responses -> brief.json")
    s.add_argument("--profile", required=True)
    s.add_argument("--plan", required=True)
    s.add_argument("--list", help="GetOrganizationList response (optional)")
    s.add_argument("--list-name")
    s.add_argument("--list-id", type=int)
    s.add_argument("--enrich", required=True, nargs="+")
    s.add_argument("--email", required=True)
    s.add_argument("--company")
    s.add_argument("--top", type=int, default=10)
    s.add_argument("--out", required=True)
    s.add_argument("--today", default=today)
    s.set_defaults(fn=cmd_score)

    s = sub.add_parser("build", help="brief.json -> HTML page")
    s.add_argument("--brief", required=True)
    s.add_argument("--deep-dir")
    s.add_argument("--events")
    s.add_argument("--inbound")
    s.add_argument("--out", required=True)
    s.set_defaults(fn=cmd_build)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
