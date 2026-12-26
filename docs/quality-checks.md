# Public repository checks

- [CI and measured backend coverage](https://github.com/bhumika-231206/opensource-compass-v2/actions/workflows/ci.yml): coverage.py reports executable lines and branches in the backend from the existing test suite. Open the latest successful job summary for the measurement. This does not measure frontend coverage or establish model accuracy.
- [CodeQL analysis](https://github.com/bhumika-231206/opensource-compass-v2/actions/workflows/codeql.yml): configured for Python and JavaScript/TypeScript on standard public runners, on code changes and weekly. A successful run does not prove absence of vulnerabilities.
- [Documentation check](https://github.com/bhumika-231206/opensource-compass-v2/actions/workflows/docs-check.yml): verifies curated evidence paths.

The existing application, locks, and deployment workflows are preserved. No external coverage hosting or paid service is used.
