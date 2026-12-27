# Conventional Commits & SemVer Reference

Standard commit format:

```text
<type>(<scope>)<!>: <description>

[optional body]

[optional footer(s)]
```

## Supported Commit Types

| Type | Purpose | Changelog Section | SemVer Bump |
| --- | --- | --- | --- |
| `feat` | New user-facing feature | Features | `minor` |
| `fix` | Bug fix | Bug Fixes | `patch` |
| `perf` | Performance improvement | Performance | `patch` |
| `refactor` | Code restructure with no behavior change | Refactoring | `patch` |
| `docs` | Documentation-only changes | Documentation | `none` |
| `test` | Adding or updating tests | Tests | `none` |
| `build` | Build system or dependency changes | Build & CI | `none` |
| `ci` | CI/CD workflow changes | Build & CI | `none` |
| `chore` | Maintenance tasks | Chores | `none` |
| `style` | Formatting, whitespace, linting | Style | `none` |

## Scopes

- Use concise, lowercase, hyphenated module names (e.g., `auth`, `billing`, `cli`, `docs`, `release`).
- Keep scopes consistent across a repository so changelog sections stay readable.
- Missing scopes trigger `RCG-010` (`INFO`) as a gentle readability reminder.

## Breaking Changes

A commit introduces a breaking change when either:
1. It includes `!` immediately before `:` (e.g., `feat(api)!: drop legacy v1 endpoint`).
2. Its body or footer contains `BREAKING CHANGE:` or `BREAKING-CHANGE:`.

Every breaking change **must** include a migration note explaining what changed and how users upgrade. Missing migration notes trigger `RCG-002` (`CRITICAL`).

Example:

```text
feat(api)!: require bearer token on all webhook routes

BREAKING CHANGE: Query-string API keys are removed. Migrate clients to pass
the Authorization: Bearer <token> header instead.
```

## SemVer Bump Matrix

| Commit Batch Contains | Highest Bump | Example (`1.2.3`) |
| --- | --- | --- |
| Any breaking change (`!:` or `BREAKING CHANGE`) | `major` | `2.0.0` |
| Any `feat` (and no breaking change) | `minor` | `1.3.0` |
| Any `fix`, `perf`, or `refactor` (no `feat`/breaking) | `patch` | `1.2.4` |
| Only `docs`, `test`, `chore`, `ci`, `build`, `style` | `none` | `1.2.3` |

## Subject Style Rules

- Keep the subject at **72 characters or fewer** (`RCG-009`).
- Start the description with a **lowercase** letter and **no trailing period** (`RCG-006`).
- Use imperative present tense (`add`, `fix`, `remove`, not `added`, `fixed`).
- Avoid vague subjects such as `wip`, `fix`, `update`, `changes`, or `misc` (`RCG-005`).
- Avoid duplicate commit subjects within the same release batch (`RCG-008`).
