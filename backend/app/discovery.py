"""Public contribution discovery, conservative filtering, and explainable ranking."""

import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Query, Response

from .discovery_client import UpstreamError, github_discovery

router = APIRouter(prefix="/api")
SLUG = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}"
TYPES = {"any", "bugs", "documentation", "features", "testing", "accessibility", "performance"}
LABELS = {"bugs": "bug", "documentation": "documentation", "features": "enhancement",
          "testing": "test", "accessibility": "accessibility", "performance": "performance"}
BEGINNER = ("good first issue", "beginner", "first-timers-only", "easy", "help wanted")
KNOWN_LANGUAGES = {"python": "Python", "javascript": "JavaScript", "typescript": "TypeScript",
                   "java": "Java", "go": "Go", "rust": "Rust", "c++": "C++"}
PROMO_CTA = re.compile(r"\b(?:we are hiring|we're hiring|apply now|send (?:your )?(?:resume|cv)|sponsored post)\b", re.I)
PROMO_TITLE = re.compile(r"^(?:hiring|join our team|job (?:opening|listing|advertisement|posting|position)|(?:summer )?internship (?:opening|listing|opportunity|position)|volunteer (?:application|position|opportunity)|recruitment (?:drive|post|announcement))\b", re.I)
PLACEHOLDER = re.compile(r"^(?:test|testing|hello|hi|todo|placeholder|asdf|issue|new issue|help)$", re.I)
NON_ENGLISH = re.compile(r"[\u0400-\u052f\u0600-\u06ff\u0900-\u097f\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")


def interpret(query):
    """Extract a few explicit intents; leave ordinary words as literal search terms."""
    q = query.strip()
    exact = re.fullmatch(rf"({SLUG})/({SLUG})", q)
    if exact:
        return {"keywords": "", "owner": exact[1], "repo": exact[2], "type": None, "beginner": False, "language": None}
    language = None
    for word, name in KNOWN_LANGUAGES.items():
        if re.search(rf"\bin\s+{re.escape(word)}\b", q, re.I):
            language = name
            q = re.sub(rf"\bin\s+{re.escape(word)}\b", " ", q, flags=re.I)
            break
    beginner = bool(re.search(r"\b(?:beginner|good first issue|first time)\b", q, re.I))
    kind = None
    for word, value in (("bug", "bugs"), ("docs", "documentation"), ("documentation", "documentation"),
                        ("feature", "features"), ("test", "testing"), ("accessibility", "accessibility"),
                        ("performance", "performance")):
        if re.search(rf"\b{word}s?\b", q, re.I):
            kind = value
            q = re.sub(rf"\b{word}s?\b", " ", q, flags=re.I)
            break
    q = re.sub(r"\b(?:beginner|good first issue|first time)\b", " ", q, flags=re.I)
    q = re.sub(r"\b(?:find|show|me|issues|repositories|repos|for|in|with)\b", " ", q, flags=re.I)
    return {"keywords": " ".join(q.split()), "owner": None, "repo": None,
            "type": kind, "beginner": beginner, "language": language}


def literal_keywords(value):
    """Prevent user text from adding GitHub search qualifiers or Boolean operators."""
    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9+#._-]*", value.lower())[:12]
    return " ".join(word for word in words if word not in ("or", "and", "not"))


def safe_url(value, kind):
    if not isinstance(value, str):
        return None
    parsed = urlsplit(value)
    if parsed.scheme != "https" or parsed.netloc != "github.com" or parsed.query or parsed.fragment:
        return None
    pattern = rf"/{SLUG}/{SLUG}" + (r"/issues/[1-9][0-9]*" if kind == "issue" else "")
    return value if re.fullmatch(pattern, parsed.path) else None


def public_repo(raw):
    return isinstance(raw, dict) and raw.get("private") is False and raw.get("visibility", "public") == "public"


def normalize_repo(raw):
    if not public_repo(raw):
        return None
    url = safe_url(raw.get("html_url"), "repo")
    if not url:
        return None
    license_data = raw.get("license")
    if not isinstance(license_data, dict):
        license_data = {}
    return {"full_name": raw.get("full_name"), "description": str(raw.get("description") or "")[:500],
            "url": url, "language": raw.get("language"), "stars": raw.get("stargazers_count", 0),
            "open_issues": raw.get("open_issues_count", 0), "updated_at": raw.get("updated_at"),
            "license": license_data.get("spdx_id") if license_data.get("spdx_id") not in (None, "NOASSERTION") else None, "public": True}


def normalize_issue(raw, repository=None, public_search=False):
    if not isinstance(raw, dict) or raw.get("state") != "open" or raw.get("locked") or "pull_request" in raw:
        return None
    url = safe_url(raw.get("html_url"), "issue")
    if not url:
        return None
    repo = repository or raw.get("repository")
    if public_search and repo is None:
        # Search uses GitHub's documented is:public qualifier. The search payload
        # omits repository metadata, so derive its name from the validated URL.
        parts = urlsplit(url).path.split("/")
        repo = {"private": False, "full_name": f"{parts[1]}/{parts[2]}"}
    if not public_repo(repo):
        return None
    title = str(raw.get("title") or "").strip()
    body = str(raw.get("body") or "")
    if len(title) < 8 or PLACEHOLDER.fullmatch(title) or PROMO_TITLE.search(title) or PROMO_CTA.search(title + " " + body[:1500]):
        return None
    if len(body.strip()) < 25 and (PLACEHOLDER.search(title) or len(title) < 20):
        return None
    labels = [x.get("name", "") for x in (raw.get("labels") or []) if isinstance(x, dict)]
    assignees = raw.get("assignees") or []
    return {"id": raw.get("id"), "number": raw.get("number"), "title": title[:300],
            "body_excerpt": body.strip()[:400], "url": url, "repository": repo.get("full_name"),
            "assignment_known": isinstance(raw.get("assignees"), list),
            "labels": labels[:20], "assignees": len(assignees) if isinstance(assignees, list) else 0,
            "comments": raw.get("comments", 0), "created_at": raw.get("created_at"),
            "updated_at": raw.get("updated_at"), "state": "open"}


def days_ago(value):
    try:
        return max(0, (datetime.now(timezone.utc) - datetime.fromisoformat(value.replace("Z", "+00:00"))).days)
    except (ValueError, AttributeError, TypeError):
        return 9999


def score(issue):
    labels = [x.lower() for x in issue["labels"]]
    body = issue["body_excerpt"]
    comments = issue["comments"] if isinstance(issue["comments"], int) and issue["comments"] >= 0 else 99
    assignment_known = issue.get("assignment_known", False)
    unassigned = assignment_known and issue["assignees"] == 0
    fresh = days_ago(issue["updated_at"])
    age = days_ago(issue["created_at"])
    actionable = len(body) >= 80 and bool(re.search(r"\b(?:expected|actual|steps|should|when|error|fix|add|implement|reproduce)\b", body, re.I))
    opportunity = {"availability": 25 if unassigned else 8,
                   "freshness": 20 if fresh <= 30 else 12 if fresh <= 180 else 4,
                   "description": 20 if actionable else 12 if len(body) >= 40 else 4,
                   "discussion": 15 if comments <= 5 else 9 if comments <= 20 else 3,
                   "activity": 20 if 2 <= age <= 365 and fresh <= 90 else 12 if fresh <= 365 else 4}
    beginner = {"labels": 35 if any(any(word in label for word in BEGINNER) for label in labels) else 8,
                "assignment": 20 if unassigned else 5,
                "clarity": 25 if actionable else 15 if len(body) >= 40 else 5,
                "discussion": 15 if comments <= 5 else 8 if comments <= 20 else 2,
                "scope": 5 if comments <= 10 and len(body) <= 3000 else 2}
    issue["scores"] = {"opportunity": sum(opportunity.values()), "beginner": sum(beginner.values()),
                       "opportunity_breakdown": opportunity, "beginner_breakdown": beginner,
                       "explanations": ["Assignment unknown" if not assignment_known else "Unassigned" if unassigned else "Already assigned",
                                        f"Last activity {fresh} days ago", f"{comments} comments",
                                        "Beginner label present" if beginner["labels"] == 35 else "No beginner label",
                                        "Description has actionable cues" if actionable else "Description clarity is limited"]}
    return issue


def filtered(issues, *, kind, beginner, unassigned, age, activity, discussion, text_language, public_search=False):
    seen = set()
    for raw in issues:
        issue = normalize_issue(raw, public_search=public_search)
        if not issue or issue["url"] in seen:
            continue
        seen.add(issue["url"])
        labels = " ".join(issue["labels"]).lower()
        if kind != "any" and LABELS[kind] not in labels:
            continue
        if beginner and not any(x in labels for x in BEGINNER):
            continue
        if unassigned and (not issue["assignment_known"] or issue["assignees"]):
            continue
        if age and days_ago(issue["created_at"]) > age:
            continue
        if activity and days_ago(issue["updated_at"]) > activity:
            continue
        if discussion is not None and (not isinstance(issue["comments"], int) or issue["comments"] > discussion):
            continue
        if text_language == "english" and NON_ENGLISH.search(issue["title"] + " " + issue["body_excerpt"]):
            continue
        yield score(issue)


def page_items(items, page, per_page, sort, diverse=False):
    if sort in ("opportunity", "beginner"):
        items.sort(key=lambda x: x["scores"][sort], reverse=True)
    elif sort in ("newest", "recently_updated"):
        items.sort(key=lambda x: x["created_at" if sort == "newest" else "updated_at"] or "", reverse=True)
    elif sort == "least_discussion":
        items.sort(key=lambda x: x["comments"])
    if diverse and sort == "opportunity":
        counts, selected, postponed = {}, [], []
        for item in items:
            repo = item["repository"]
            (selected if counts.get(repo, 0) < 2 else postponed).append(item)
            counts[repo] = counts.get(repo, 0) + 1
        items = selected + postponed
    start = (page - 1) * per_page
    return items[start:start + per_page], {"page": page, "per_page": per_page,
                                            "candidate_count": len(items), "has_next": start + per_page < len(items),
                                            "pool_limit": 100, "exhaustive": False}


def fail(error, response):
    if error.retry_after:
        response.headers["Retry-After"] = str(error.retry_after)
    raise HTTPException(status_code=error.status, detail=error.detail,
                        headers={"Retry-After": str(error.retry_after)} if error.retry_after else None)


@router.get("/discovery/issues")
async def issues(response: Response, q: str = Query("", max_length=120), language: str = Query("", max_length=40),
                 contribution_type: str = Query("any"), beginner: bool = False, unassigned: bool = False,
                 max_age_days: int | None = Query(None, ge=1, le=3650),
                 active_within_days: int | None = Query(None, ge=1, le=3650),
                 max_comments: int | None = Query(None, ge=0, le=1000),
                 text_language: str = Query("english"), sort: str = Query("opportunity"),
                 page: int = Query(1, ge=1, le=5), per_page: int = Query(20, ge=1, le=20)):
    if contribution_type not in TYPES or text_language not in ("english", "all") or sort not in ("opportunity", "beginner", "newest", "recently_updated", "least_discussion"):
        raise HTTPException(422, "Invalid discovery filter")
    if language and not re.fullmatch(r"[A-Za-z][A-Za-z0-9+#.-]{0,39}", language):
        raise HTTPException(422, "Invalid programming language")
    intent = interpret(q)
    language = language or intent["language"] or ""
    kind = contribution_type if contribution_type != "any" else intent["type"] or "any"
    if intent["owner"]:
        return await repo_issues(intent["owner"], intent["repo"], response, contribution_type=kind,
                                 beginner=beginner or intent["beginner"], unassigned=unassigned,
                                 max_age_days=max_age_days, active_within_days=active_within_days,
                                 max_comments=max_comments, text_language=text_language, language=language, sort=sort,
                                 page=page, per_page=per_page)
    parts = [literal_keywords(intent["keywords"]), "is:issue", "is:open", "is:public", "archived:false"]
    if language:
        parts.append(f"language:{language}")
    if kind != "any":
        parts.append(f"label:{LABELS[kind]}")
    if unassigned:
        parts.append("no:assignee")
    try:
        raw = await github_discovery.search_issues(" ".join(x for x in parts if x))
    except UpstreamError as error:
        fail(error, response)
    if not isinstance(raw, dict) or not isinstance(raw.get("items"), list):
        raise HTTPException(502, "GitHub returned an invalid response")
    results = list(filtered(raw.get("items", []), kind=kind, beginner=beginner or intent["beginner"],
                            unassigned=unassigned, age=max_age_days, activity=active_within_days,
                            discussion=max_comments, text_language=text_language, public_search=True))
    selected, pagination = page_items(results, page, per_page, sort, diverse=True)
    return {"items": selected, "pagination": pagination, "limitations": [
        "Ranking covers at most 100 GitHub candidates and is not exhaustive.",
        "English filtering is a script heuristic; programming language is a separate repository filter.",
        "Public repository status does not verify an open-source license."],
        "upstream": {"total_count": raw.get("total_count"), "incomplete_results": raw.get("incomplete_results", False)}}


@router.get("/discovery/repositories")
async def repositories(response: Response, q: str = Query("", max_length=120), language: str = Query("", max_length=40),
                       sort: str = Query("best_match"), page: int = Query(1, ge=1, le=5),
                       per_page: int = Query(20, ge=1, le=20)):
    if sort not in ("best_match", "stars", "recently_updated"):
        raise HTTPException(422, "Invalid sort")
    if language and not re.fullmatch(r"[A-Za-z][A-Za-z0-9+#.-]{0,39}", language):
        raise HTTPException(422, "Invalid programming language")
    intent = interpret(q)
    language = language or intent["language"] or ""
    if intent["owner"]:
        try:
            raw = await github_discovery.repository(intent["owner"], intent["repo"])
        except UpstreamError as error:
            fail(error, response)
        repo = normalize_repo(raw)
        if not repo:
            raise HTTPException(404, "Public repository not found")
        results = [repo] if not language or str(repo["language"] or "").lower() == language.lower() else []
        total = len(results)
    else:
        query = " ".join(x for x in (literal_keywords(intent["keywords"]), "is:public", "archived:false",
                                     f"language:{language}" if language else "") if x)
        try:
            raw = await github_discovery.search_repositories(query)
        except UpstreamError as error:
            fail(error, response)
        if not isinstance(raw, dict) or not isinstance(raw.get("items"), list):
            raise HTTPException(502, "GitHub returned an invalid response")
        results = [r for x in raw.get("items", []) if (r := normalize_repo(x))]
        total = raw.get("total_count")
    if sort == "stars":
        results.sort(key=lambda x: x["stars"], reverse=True)
    elif sort == "recently_updated":
        results.sort(key=lambda x: x["updated_at"] or "", reverse=True)
    start = (page - 1) * per_page
    return {"items": results[start:start + per_page],
            "pagination": {"page": page, "per_page": per_page, "candidate_count": len(results),
                           "has_next": start + per_page < len(results), "pool_limit": 100, "exhaustive": False},
            "limitations": ["Results cover at most 100 GitHub candidates.",
                            "Public repository status does not verify an open-source license."],
            "upstream": {"total_count": total, "incomplete_results": raw.get("incomplete_results", False) if not intent["owner"] else False}}


@router.get("/repos/{owner}/{repo}/issues")
async def repo_issues(owner: str, repo: str, response: Response,
                      contribution_type: str = Query("any"), language: str = Query("", max_length=40),
                      beginner: bool = False, unassigned: bool = False,
                      max_age_days: int | None = Query(None, ge=1, le=3650),
                      active_within_days: int | None = Query(None, ge=1, le=3650),
                      max_comments: int | None = Query(None, ge=0, le=1000),
                      text_language: str = Query("english"), sort: str = Query("opportunity"),
                      page: int = Query(1, ge=1, le=5), per_page: int = Query(20, ge=1, le=20)):
    if not re.fullmatch(SLUG, owner) or not re.fullmatch(SLUG, repo):
        raise HTTPException(422, "Invalid repository name")
    if contribution_type not in TYPES or text_language not in ("english", "all") or sort not in ("opportunity", "beginner", "newest", "recently_updated", "least_discussion"):
        raise HTTPException(422, "Invalid discovery filter")
    if language and not re.fullmatch(r"[A-Za-z][A-Za-z0-9+#.-]{0,39}", language):
        raise HTTPException(422, "Invalid programming language")
    try:
        metadata = await github_discovery.repository(owner, repo)
        if not public_repo(metadata):
            raise HTTPException(404, "Public repository not found")
        raw = (await github_discovery.repository_issues(owner, repo)
               if not language or str(metadata.get("language") or "").lower() == language.lower() else [])
    except UpstreamError as error:
        fail(error, response)
    if not isinstance(raw, list):
        raise HTTPException(502, "GitHub returned an invalid response")
    results = list(filtered(({**x, "repository": metadata} for x in raw), kind=contribution_type,
                            beginner=beginner, unassigned=unassigned, age=max_age_days,
                            activity=active_within_days, discussion=max_comments, text_language=text_language))
    selected, pagination = page_items(results, page, per_page, sort)
    return {"repository": normalize_repo(metadata), "items": selected, "pagination": pagination,
            "limitations": ["Only the first 100 open GitHub issue candidates are ranked.",
                            "GitHub's repository issue endpoint also includes pull requests; these are excluded."],
            "upstream": {"total_count": metadata.get("open_issues_count"), "incomplete_results": False}}
