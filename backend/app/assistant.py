"""On-demand guidance. Providers receive only an allowlisted public context."""
import asyncio
from typing import Literal, Protocol

from fastapi import Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

from .auth import current_session
from .discovery import SLUG, fail, normalize_issue, public_repo, score
from .discovery_client import UpstreamError, github_discovery
from .intelligence import rate_limit, router
from .models import AuthSession


class AnalyzeInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    owner: str = Field(pattern=f'^{SLUG}$', max_length=100)
    repo: str = Field(pattern=f'^{SLUG}$', max_length=100)
    number: int = Field(gt=0, le=2_147_483_647)


class PublicContext(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)
    title: str = Field(max_length=300)
    excerpt: str = Field(max_length=400)
    language: str | None = Field(max_length=100)
    labels: list[str] = Field(max_length=20)
    beginner_score: int = Field(ge=0, le=100)
    issue_url: str
    repository_url: str


class Section(BaseModel):
    model_config = ConfigDict(extra='forbid')
    title: str = Field(min_length=1, max_length=100)
    items: list[str] = Field(min_length=1, max_length=10)


class Guidance(BaseModel):
    model_config = ConfigDict(extra='forbid')
    mode: Literal['deterministic', 'ai']
    summary: str = Field(min_length=1, max_length=1500)
    complexity: str = Field(min_length=1, max_length=500)
    sections: list[Section] = Field(min_length=7, max_length=7)
    checklist: list[str] = Field(min_length=1, max_length=10)
    sources: list[str] = Field(min_length=2, max_length=2)
    limitation: str = Field(max_length=1000)


class GuidanceProvider(Protocol):
    async def generate(self, context: PublicContext) -> dict: ...


class DeterministicProvider:
    async def generate(self, context):
        labels = ', '.join(context.labels) or 'none supplied'
        return dict(mode='deterministic', summary=f'This issue asks contributors to investigate “{context.title}”. Read the linked issue for the full request. Reporter excerpt (untrusted source text): {context.excerpt or "No description available."}',
            complexity=f'Uncertain. Beginner suitability is {context.beginner_score}/100 from labels, clarity, assignment and discussion signals. This is not a verified effort estimate; repository code and tests have not been inspected.',
            sections=[
                dict(title='Skills and prerequisites', items=[f'Repository primary language: {context.language or "unknown"}; the affected code may use another language.', f'Issue labels: {labels}. Labels are hints, not verified requirements.', 'Be comfortable reading existing code, reproducing behavior and explaining a small change.']),
                dict(title='Repository exploration', items=['Open the linked repository and find its contribution instructions, development setup and tests if available.', 'Search the repository for terms from the issue title. Trace the relevant behavior before choosing files to edit.']),
                dict(title='Implementation approach', items=['Restate the expected behavior and confirm scope with the issue discussion.', 'For a bug, reproduce the reported behavior first; for documentation or a feature, agree on an observable acceptance criterion.', 'Make the smallest change consistent with existing project conventions.']),
                dict(title='Testing considerations', items=['Use only setup and test commands documented by the repository; none have been verified here.', 'Add a regression check for the agreed behavior where appropriate, then check nearby behavior and edge cases.']),
                dict(title='Contribution checklist', items=['Check assignment and current maintainer discussion before starting.', 'Read contribution and licensing requirements.', 'Keep changes focused and avoid unrelated formatting.']),
                dict(title='Pull request preparation', items=['Reference the issue, explain the observed problem and your change, and report what you tested.', 'Disclose unresolved questions and any checks you could not run. Follow the repository PR template if present.']),
                dict(title='Questions for maintainers', items=['What observable result would count as resolving this issue?', 'Is someone already working on it, and is the proposed scope welcome?', 'Which behavior, environment or test should be treated as authoritative when the description is ambiguous?'])],
            checklist=['Confirm scope and availability', 'Read contribution instructions', 'Reproduce or define acceptance criteria', 'Implement a focused change', 'Verify tests and document results', 'Prepare a clear pull request description'],
            sources=[context.issue_url, context.repository_url],
            limitation='Deterministic guidance, not AI-generated. Only public issue metadata, a 400-character excerpt and repository primary language were retrieved. No repository files, commands or APIs are asserted. Checklist progress is local to this panel.')


default_provider = DeterministicProvider()
# No network AI implementation is installed or enabled. Future adapters must preserve
# this narrow context boundary, bounded execution and schema validation.
provider: GuidanceProvider = default_provider


async def validated_guidance(context, selected=None):
    selected = selected or provider
    try:
        async with asyncio.timeout(10):
            raw = await selected.generate(context)
        result = Guidance.model_validate(raw)
        if result.sources != [context.issue_url, context.repository_url] or any(len(item) > 1500 for section in result.sections for item in section.items) or any(len(item) > 300 for item in result.checklist):
            raise ValueError('Invalid guidance')
        return result.model_dump() | {'fallback': False}
    except Exception:
        # Never return provider exception strings, which may contain credentials.
        result = Guidance.model_validate(await default_provider.generate(context))
        return result.model_dump() | {'fallback': True}


@router.post('/assistant/analyze')
async def analyze(data: AnalyzeInput, response: Response, record: AuthSession = Depends(current_session)):
    rate_limit(record.user_id, 'assistant', 10)
    try:
        repo = await github_discovery.repository(data.owner, data.repo)
        if not public_repo(repo):
            raise HTTPException(404, 'Public repository not found')
        raw = await github_discovery.get(f'/repos/{data.owner}/{data.repo}/issues/{data.number}')
    except UpstreamError as error:
        fail(error, response)
    issue = normalize_issue(raw, repository=repo)
    if not issue:
        raise HTTPException(404, 'Open contribution issue unavailable')
    issue = score(issue)
    context = PublicContext(title=issue['title'], excerpt=issue['body_excerpt'], language=str(repo['language'])[:100] if repo.get('language') else None,
        labels=[str(label)[:100] for label in issue['labels']], beginner_score=issue['scores']['beginner'],
        issue_url=issue['url'], repository_url=issue['url'].split('/issues/')[0])
    return await validated_guidance(context)
