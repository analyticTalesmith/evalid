# DR-0001: Pin a patched transitive cross-spawn dependency

- **Status:** accepted
- **Date:** 2026-12-13
- **Applies to:** dependency maintenance

## Decision

Keep the S1-pinned Promptfoo version and force `cross-spawn` to 7.1.1 through the root npm `overrides` field. Lock the dependency tree and confirm the audit reports no affected versions.

## Reason

The generated lockfile reported three critical advisories through Promptfoo's transitive `@opencode-ai/sdk` dependency. The affected `cross-spawn` releases allow command or argument injection on Windows. GitHub's reviewed advisories identify 7.1.1 as the patched release and recommend npm `overrides` as a workaround:

- [GHSA-ghv9-86vm-4v8m](https://github.com/advisories/GHSA-ghv9-86vm-4v8m)
- [GHSA-m6qr-m48x-3xhh](https://github.com/advisories/GHSA-m6qr-m48x-3xhh)
- [GHSA-w3gc-668g-rf8f](https://github.com/advisories/GHSA-w3gc-668g-rf8f)

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| Override `cross-spawn` to 7.1.1 | Keeps the current Promptfoo integration and selects the patched release | Must be rechecked when Promptfoo changes its dependency tree |
| Downgrade Promptfoo to the version npm audit suggests | Avoids an override | Gives up later Promptfoo releases and their fixes/features |
| Accept the reported tree | No dependency change | Leaves a known Windows command-injection exposure in the development toolchain |

## Consequences

The npm lockfile must resolve every `cross-spawn` copy to 7.1.1. Re-run the audit after Promptfoo or its provider SDK is upgraded.

## Revisit when

Promptfoo no longer brings in an affected `cross-spawn` version, or npm audit reports the override as incompatible.
