"""Owner-specific ranking over bounded, cached public discovery candidates."""
import asyncio
import re
import time
from collections import OrderedDict

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from .auth import current_session
from .database import get_session
from .discovery import BEGINNER, LABELS, fail, filtered, public_repo
from .discovery_client import UpstreamError, github_discovery
from .models import AuthSession, Preference
from .workspace import preference_payload

router = APIRouter(prefix="/api/workspace", tags=["intelligence"])

# Per-process, bounded owner limiter. Public response cache stays in the GitHub client.
limits = OrderedDict()

def rate_limit(owner, action, maximum):
    now = time.monotonic()
    key = (owner, action)
    hits = [stamp for stamp in limits.get(key, []) if now - stamp < 60]
    if len(hits) >= maximum:
        raise HTTPException(429, "Please wait before trying again", headers={"Retry-After": "60"})
    limits[key] = hits + [now]
    limits.move_to_end(key)
    while len(limits) > 4096:
        limits.popitem(last=False)


def has_preferences(p):
    return any(p[key] for key in ("languages", "skills", "contribution_types", "beginner_friendly", "unassigned_only")) or p['experience_level'] != 'unspecified'


def compatibility(issue, p, language=None):
    """Evidence-backed lower bound: unknown signals earn zero, never invented matches."""
    signals = []
    text = ' '.join([issue['title'], issue['body_excerpt'], *issue['labels']]).casefold()
    labels = ' '.join(issue['labels']).casefold()
    beginner = any(word in labels for word in BEGINNER)
    def add(name, weight, value, evidence):
        signals.append(dict(signal=name, weight=weight, value=value, evidence=evidence))
    if p['languages']:
        value = None if not language else int(language.casefold() in [s.casefold() for s in p['languages']]) * 100
        add('language', 30, value, f'Repository primary language: {language}' if language else 'Repository language unavailable; no points awarded')
    if p['skills']:
        matches = [skill for skill in p['skills'] if re.search(r'(?<!\w)' + re.escape(skill.casefold()) + r'(?!\w)', text)]
        add('skills', 25, 100 * len(matches) / len(p['skills']), 'Text mentions: ' + ', '.join(matches) if matches else 'No preferred skill mentioned in retrieved text; ability is not verified')
    if p['contribution_types']:
        matches = [kind for kind in p['contribution_types'] if LABELS[kind] in labels]
        add('interests', 20, 100 if matches else 0, 'Matching labels: ' + ', '.join(matches) if matches else 'No matching contribution label')
    if p['experience_level'] != 'unspecified':
        # Beginner fit says nothing about intermediate/advanced difficulty.
        add('experience', 10, issue['scores']['beginner'] if p['experience_level'] == 'beginner' else None,
            'Beginner suitability proxy; estimated difficulty' if p['experience_level'] == 'beginner' else 'Intermediate/advanced difficulty cannot be established from this context')
    if p['beginner_friendly']:
        add('beginner preference', 10, 100 if beginner else 0, 'Beginner label present' if beginner else 'No beginner label')
    if p['unassigned_only']:
        add('availability preference', 5, (100 if issue['assignees'] == 0 else 0) if issue.get('assignment_known') else None, 'Assignment status from GitHub' if issue.get('assignment_known') else 'Assignment status unavailable')
    total = sum(s['weight'] for s in signals)
    value = round(sum(s['weight'] * (s['value'] or 0) for s in signals) / total) if total else 0
    return {'score': value, 'evidence_coverage': round(100 * sum(s['weight'] for s in signals if s['value'] is not None) / total) if total else 0,
            'signals': signals, 'interpretation': 'Evidence-backed estimate; unknown signals earn zero, not a claim of incompatibility.'}


@router.get('/recommendations')
async def recommendations(response: Response, record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    rate_limit(record.user_id, 'recommendations', 20)
    p = preference_payload(db.get(Preference, record.user_id))
    if not has_preferences(p):
        return {'items': [], 'needs_preferences': True, 'limitations': ['Set preferences to enable personalized ranking.']}
    languages = [value for value in p['languages'] if re.fullmatch(r'[A-Za-z][A-Za-z0-9+#.-]{0,39}', value)][:3]
    queries = languages or [None]
    results = []
    try:
        for language in queries:
            query = 'is:issue is:open is:public archived:false'
            if language:
                query += f' language:{language}'
            if p['unassigned_only']:
                query += ' no:assignee'
            raw = await github_discovery.get('/search/issues', {'q': query, 'per_page': 30 if languages else 100, 'page': 1})
            if not isinstance(raw, dict) or not isinstance(raw.get('items'), list):
                raise UpstreamError()
            candidates = raw['items'][:30 if languages else 100]
            if p['unassigned_only']:
                candidates = [item for item in candidates if isinstance(item, dict) and item.get('assignees') == []]
            results.extend(filtered(candidates, kind='any', beginner=p['beginner_friendly'],
                unassigned=p['unassigned_only'], age=None, activity=None, discussion=None, text_language='all', public_search=True))
        results = list({item['url']: item for item in results}.values())
        repos = list(dict.fromkeys(item['repository'] for item in results))[:12]
        async def metadata(name):
            try:
                return name, await github_discovery.repository(*name.split('/'))
            except UpstreamError:
                return name, None
        metadata_by_repo = dict(await asyncio.gather(*(metadata(name) for name in repos)))
    except UpstreamError as error:
        fail(error, response)
    ranked = []
    for item in results:
        repo = metadata_by_repo.get(item['repository'])
        if repo is not None and (not public_repo(repo) or repo.get('archived')):
            continue
        item['compatibility'] = compatibility(item, p, repo.get('language') if repo else None)
        item['personalized_score'] = round(.50 * item['scores']['opportunity'] + .35 * item['compatibility']['score'] + .15 * item['scores']['beginner'], 1)
        ranked.append(item)
    ranked.sort(key=lambda item: (-item['personalized_score'], item['url']))
    counts, selected = {}, []
    for item in ranked:
        name = item['repository']
        if counts.get(name, 0) >= 2:
            continue
        counts[name] = counts.get(name, 0) + 1
        selected.append(item)
    return {'items': selected[:20], 'needs_preferences': False, 'candidate_count': len(results),
            'limitations': ['50% opportunity + 35% compatibility + 15% beginner suitability. All scores are estimates.',
                'Up to 100 candidates, or 30 for each of the first three searchable preferred languages; at most 12 repository metadata lookups.',
                'At most two results per repository. Unknown evidence earns no compatibility points. Public status does not verify a license.']}
