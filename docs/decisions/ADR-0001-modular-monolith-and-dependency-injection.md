# ADR 0001: Modular monolith with explicit dependency injection

- **State:** accepted
- **Date:** 2026-12-12
- **Applies to:** the application and statistics modules

## Context

The project needs to grow from a local evaluation loop into reusable evaluation and psychometric capabilities. A tightly coupled CLI would make replacing the result format, analysis method, or report path expensive. A plugin framework or distributed services would add ceremony before there is a second implementation or deployment need. The user chose a modular monolith with dependency injection so modules can be swapped as the project expands.

## Decision

Keep one Python application with cohesive modules and typed ports at boundaries that have plausible replacements: evaluation-run input, analysis orchestration, and report output. Select adapters in one composition root and pass dependencies through constructors or function parameters. Keep statistical calculations pure and independent of Promptfoo, I/O, and presentation. Use the standard library for dependency injection; do not add a container or plugin registry without a demonstrated need.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Direct imports between the CLI, Promptfoo reader, statistics, and report | Least initial code | Makes changes to one boundary ripple through the application |
| **Modular monolith with typed ports and explicit injection** | Local deployment stays simple; implementations can be replaced at clear boundaries | Requires keeping contracts small and avoiding speculative interfaces |
| Plugin framework or microservices | Strong runtime isolation and independent deployment | Adds configuration, operations, and versioning costs with no current need |

## Consequences

The local CLI is the composition root. Domain data contracts are independent of Promptfoo exports; the Promptfoo adapter maps its versioned JSON into those contracts. The comparison service receives a run reader, analyzer, and report writer rather than constructing them. A future result adapter, analysis strategy, or report format can be added behind the relevant port. There is no promise of a stable external Python API until first consumer adoption.

## Revisit when

There is a second real implementation for a boundary, separate deployment/scaling is required, or a port causes more indirection than it saves. Preserve the user-visible workflow while changing internals; do not introduce distributed infrastructure just to demonstrate a pattern.
