# Initial Fill

Initial fill is the first useful content layer added to a repository's LLM Wiki. It should make future work easier without pretending to fully document the project.

## Sources to Read

- README and root docs
- agent docs: `AGENTS.md`, `CLAUDE.md`, `.cursorrules`
- package/build/test config
- app/service entrypoints
- routing/API/deploy/config files if present
- active plans or research docs if present

## Starter Pages

Recommended baseline:

- `architecture/project-overview.md`
- `architecture/tech-stack.md`
- `architecture/repository-map.md`
- 1-3 core component pages
- `decisions/llm-wiki-adoption.md`
- real quirks only if discovered

For mature projects, 8-14 concise pages can be appropriate.

## Quality Criteria

- Each topic page has one row in its owning catalog.
- `log.md` has an init/ingest entry.
- Pages cite source context at the bottom.
- Runtime pages include verification notes.
- Wiki does not duplicate README wholesale.
- Quirks are real, not invented to fill space.
- `scripts/lint.sh` passes.

## Example: Frontend or Mobile App

- `architecture/repository-map.md`
- `components/app-shell-routing.md`
- `components/api-layer.md`
- `components/auth-password-reset.md`
- `components/shop-payment-flow.md`
- `components/i18n.md`
- `components/native-diagnostics.md`
- 1-2 real `quirks/` pages

## Example: Backend Service

- `architecture/repository-map.md`
- `architecture/runtime-and-deploy.md`
- `components/http-api.md`
- `components/auth.md`
- `components/storage.md`
- `components/background-jobs.md`
- real `quirks/` pages if discovered

## Anti-Patterns

- Copying full docs into wiki.
- Creating generic pages that do not help future work.
- Inventing quirks or decisions.
- Ignoring current code when docs are stale.
- Writing vendor-specific instructions into durable wiki pages.
