<!--
Sync Impact Report
Version change: not established -> 1.0.0
Modified principles: none; this establishes the initial project principles.
Added sections: Product and Data Constraints, Development Workflow.
Populated sections: Core Principles (8 principles), Governance.
Removed sections: none.
Follow-up TODO: confirm the original ratification date and replace
  TODO(RATIFICATION_DATE).
-->

# Currency Converter Constitution

## Core Principles

### I. Specification Is the Source of Truth
All product requirements and acceptance criteria MUST be recorded in self-contained
Markdown artifacts in the repository. No requirement may exist only in conversation.
Plans, tasks, and implementation MUST trace back to and comply with the specification,
so another AI agent can execute the work without access to this chat.

### II. Resilient User-Facing Operation
Network errors, empty or malformed source responses, missing cache, and invalid user
input MUST be handled without crashing or terminating the application. Each failure
MUST produce a clear user-facing message and leave the application running.

### III. Transparent Exchange-Rate Provenance
Every conversion result MUST display the exchange-rate date and data source. If cached
rates are used or a fallback date is selected, the application MUST explicitly tell the
user.

### IV. Correct Monetary Arithmetic
Conversion amounts, rates, and intermediate money calculations MUST use decimal
arithmetic, never binary floating-point arithmetic. The feature specification MUST
define the precision and rounding rule, and the same rule MUST be applied consistently
in both conversion directions.

### V. Testable Separation
Parsing, conversion, validation, caching, and date fallback logic MUST be separated
from the GUI and network access so they can be unit tested offline. Tests MUST NOT call
the real network. The repository MUST document one command that runs all tests.

### VI. Minimal Dependencies and Scope
The implementation MUST use the minimum dependencies needed to satisfy the
specification. It MUST NOT require API keys or secrets, or add features that are not
specified.

### VII. Durable Local Cache
The last successful source response MUST be cached locally and remain available after
the application restarts. An unsuccessful, empty, or malformed response MUST NOT
replace the last successful cached response.

### VIII. Explicit Git Workflow
Work MUST use separate branches for the specification, implementation, and test
stages. Commits MUST have meaningful messages, and changes MUST reach `main` only
through a Pull Request. Specification artifacts MUST be committed before implementation
begins.

## Product and Data Constraints

- The Currency Converter MUST provide a graphical user interface as a desktop or web
  application; a console-only interface is not acceptable.
- Exchange rates MUST come from the official National Bank of Moldova (BNM) source.

## Development Workflow

- Before implementation, ensure the specification artifacts are committed and the plan
  and tasks comply with this constitution.
- Implement and test work on their respective stage branches, and merge each stage into
  `main` only through a Pull Request.
- Keep the single documented test command offline; tests must use controlled data and
  must not depend on BNM availability.

## Governance

This constitution defines the project's non-negotiable governance and engineering
constraints. Feature specifications define feature behavior within those constraints;
plans, tasks, implementation, and reviews MUST comply with both.

Amendments require an explicit, reviewed commit. Each amendment MUST update the
constitution version and last-amended date. Use semantic versioning: MAJOR for
backward-incompatible governance changes or removals, MINOR for added principles or
material expansions, and PATCH for clarifications and non-semantic wording changes.
The original ratification date is retained across amendments.

Every specification, plan, task set, implementation review, and Pull Request MUST be
checked for compliance. Any conflict MUST be resolved by amending the relevant
specification or constitution through its governing process before proceeding.

**Version**: 1.0.0 | **Ratified**: TODO(RATIFICATION_DATE): confirm original adoption date | **Last Amended**: 2026-12-01
