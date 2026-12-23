# For AI agents

`typola` ships artifacts for coding agents alongside its code. This page lists
them, says where each lives in the repository, and points at the
machine-readable copies of this documentation.

## Skills

Skills are folders holding a `SKILL.md` (the [Agent Skills](https://agentskills.io) format): a description that tells an agent when to use it and a body with the procedure. Install one into your agent with `gh skill` (any host: `--agent claude-code`, `copilot`, `cursor`, `codex`, `gemini`), or use the copy bundled in the wheel.

### `typola-dev`

Typola-specific operational know-how — publishing new versions of typola to PyPI, refreshing or updating the Hugging Face Space (thorwhalen-typola.hf.space), the typola Dockerfile pin convention, and the CLDF source URL pattern in typola/sources/catalog.py. Use this skill whenever the user works inside the typola repository or asks about “publishing typola”, “updating typola space”, “rebuilding typola space”, “typola release”, “typola maintenance”, or “typola webapp”. For the wads CI auto-bump push-back / version-sync issue (which is universal to wads-managed repos, not typola-specific), see the wads-ci-fix skill. For HF Space deploys in general (not just typola), see the hf-space-deploy skill in hfdol.

```bash
gh skill install thorwhalen/typola typola-dev --agent claude-code
```

Source: [`skills/typola-dev`](https://github.com/thorwhalen/typola/tree/HEAD/skills/typola-dev).

## Instruction files

Files agents read before working in this repository.

- [`.claude/CLAUDE.md`](https://github.com/thorwhalen/typola/tree/HEAD/.claude/CLAUDE.md): read by Claude Code

## Machine-readable documentation

This site publishes the same documentation in forms that fit an agent’s context window:

- [`llms.txt`](https://thorwhalen.github.io/typola/llms.txt): an index of every page with a one-line description ([llms.txt](https://llmstxt.org) format)
- [`typola.md`](https://thorwhalen.github.io/typola/typola.md): the whole documentation as one Markdown file
- `<page>.html.md`: a rendered Markdown twin of every page, advertised from each page’s `<head>` with `<link rel="alternate" type="text/markdown">`
- [`objects.inv`](https://thorwhalen.github.io/typola/objects.inv): the Sphinx inventory: a symbol-to-URL index (`sphobjinv convert plain objects.inv -`)
