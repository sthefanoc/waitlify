# Repository workflow instructions

## Branches and pull request targets

- There should always be two branches: `staging` and `production`.
- The `staging` branch is used to test the changes before they are deployed to production.
- The `production` branch is used to deploy the changes to the production environment.
- Always use `staging` as the base branch for new work.
- Target pull requests at `staging` unless the user specifically requests another target.
- Name branches `{type}/{slugified-title}`.
- Use a lowercase, hyphen-separated title slug that concisely describes the work; omit redundant wording.
- These branch naming rules take precedence over a default `codex/` prefix.

## Commits

Use `type: description` and keep commit messages lowercase unless doing so would lose meaning (for example, case-sensitive identifiers).

Allowed types:
- `feat`: introduces a new feature.
- `fix`: fixes a bug.
- `chore`: changes unrelated to a fix or feature that do not modify source or test files (for example, maintenance updates to dependencies).
- `refactor`: changes code without fixing a bug or adding a feature.
- `docs`: updates documentation, such as README or other Markdown files.
- `style`: changes formatting without changing code meaning, such as whitespace or missing semicolons.
- `test`: adds or corrects tests.
- `perf`: improves performance.
- `ci`: changes continuous integration.
- `build`: changes the build system or external dependencies.
- `revert`: reverts a previous commit.

Examples:
- `fix: region selector count name`
- `feat: add util function to pre-select region`

## Pull requests

Use the following PR description structure. Replace placeholders with concrete details and omit cross-repository links when they do not apply. List every changed file with a brief description. Report only tests actually run as completed; leave pending checks unchecked and explain any tests that were not run.
The PR title should follow this format: `{type} {title}` (eg. `Fix clarify region selection title`).
Below, the format for the PR description.

```markdown
## PR Title (eg. "Fix clarify region selection title")
### Description
- Detailed explanation of the implementation.
- Files changed:
  - `path/to/file`: brief description of changes.

### Notes
- Things requiring particular attention: things that might need fixing in the future, decision that will impact other parts of the codebase, etc.

### Tests
- [ ] Test one
- [ ] Test two
- [ ] Automated tests
- [ ] Manual tests
    - [ ] Manual test I need to do here

### Related Tickets
- Related PR: [link](url) (if any)
```

## Workflow

When starting work on a new feature or bug fix:
1. Read the ticket and its acceptance criteria.
2. Create a new branch with the naming convention `{type}/{slugified-title}` (eg. `fix/clarify-region-selection-title`).
3. Push the branch to the repository.
4. If the active branch in my local environment is staging, pull the changes from staging to my local environment and checkout the created branch.
5. If there's another active branch in my local environment, ask me if I want to work in a separate worktree or if I want to checkout staging and checkout the created branch in my local environment.
6. Use Claude Opus 5.5 on Medium to implement the feature or bug fix. If there are no more tokens, ask me if I want to use the models from Codex.
7. Run the relevant validation.
8. Run a code review and add the review findings to a separate comment. Each review comment should have: type, severity, complexity, and description fields.
9. Record additional fixes and follow-up findings in the same comment thread where supported.
10. Open a pull request with the branch according to the orientations above.
11. Ask me to review the changes.

## Waitlify development conventions

- Work on one approved milestone at a time. Inspect the current diff, read docs/milestones and propose acceptance checks before edits. Preserve local work. Never force push.
- Keep Django domains in apps/api/modules and strict React TypeScript in apps/web. Add modules only with working behavior. Keep business rules outside transport code when appropriate.
- Use settings.AUTH_USER_MODEL for relationships. Scope every tenant query and mutation to authorized ownership on the server. Test cross-owner denial. Treat public routes as explicit exceptions. Preserve session authentication and CSRF.
- Use PostgreSQL for constraint and transaction tests. Include migrations and update OpenAPI for API changes. Keep secrets, personal data and payment details out of logs, fixtures and Git.
- Run README checks and report actual results. Document changes in README, architecture, ERD, relevant decisions and milestone checklist. Mark unverified items explicitly.
- For each milestone write blog/NN-descriptive-slug.md in professional English, generally 1,000–1,800 words. Include YAML title, description, quoted ISO date, tags and status draft. Use Introduction, What We Are Building, Architectural Decisions, Implementation, Challenges and Solutions, Testing and Validation, Lessons Learned and Next Steps. Link real GitHub files, quote accurate excerpts and describe only observed results. Leave publication to the owner.
