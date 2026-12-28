# DR 0043: Product name Evalid

- **Status:** accepted
- **Date:** 2026-12-22
- **Applies to:** product name, package and command names, branding

## Decision

The product is named **Evalid** (eval + valid). The command, the package and, after the rename, the Python import are `evalid`. "Eval platform" stays as the internal name until the rename lands.

The rename of code, docs and examples is a separate change and is not made by this record.

## Reason

The maintainer chose it on 2026-12-22 from a shortlist. It says what the product does in one word: it checks whether an eval is valid and whether a change it reports is real. It is short enough to type as a command (`evalid compare ...`).

## Alternatives

- **Longer or more technical names,** such as Evalidity and Measurand. Rejected: harder to say, or in need of explaining.
- **Names already used by eval or developer tools.** Rejected.

## Consequences

- Brand and product planning use Evalid ([evalid.md](../product/evalid.md)).
- The code rename touches the package name, the CLI entry point, the import path, docs, examples and tests.

## Revisit when

A conflicting name in software testing or evaluation comes to light.
