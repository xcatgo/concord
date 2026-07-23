# Review Standards

These are Concord's default global review standards for Codex.

Team standards may be added at `~/.codex/usr/review-standards/_team.md`. Project standards may be added at `.concord/review-standards.md`.

## General

- Correctness: changed behavior must match the accepted requirement.
- Boundaries: empty, null, single-item, large, and invalid inputs must be handled when relevant.
- Error handling: failures must not be silently swallowed.
- Resource management: files, handles, processes, connections, and locks must be released.
- Security: external input must be validated; secrets must not be hard-coded.
- Contracts: public interfaces must remain compatible unless the accepted plan changes them.
- Tests: behavior changes need tests unless the requirement explicitly waives them.
- Maintainability: avoid unrelated refactors, hidden global state, and unnecessary abstractions.

## Language: Python

- Avoid mutable default arguments.
- Avoid bare `except`.
- Validate path and subprocess inputs.

## Language: JavaScript

- Await promises or intentionally handle them.
- Avoid blocking the event loop in request paths.
- Validate untrusted data before using it in filesystem, shell, or network operations.

## Language: C/C++

- Avoid undefined behavior, out-of-bounds access, and lifetime bugs.
- Pair ownership and release responsibilities clearly.

## Language: Go

- Check returned errors.
- Avoid goroutine leaks; use context cancellation where appropriate.
