# DR-0003: Cross-modal, end-to-end evaluation scope

- **Status:** accepted
- **Date:** 2026-12-13
- **Applies to:** product scope and roadmap

## Decision

Evalid evaluates AI systems from input through component and workflow stages to final outcomes, across text, images, audio, video, web interfaces, structured/tool outputs, and future modalities as justified by use cases. Keep the evaluation core modality- and architecture-neutral, with task-specific evaluators and adapters; build modality coverage incrementally rather than promising every modality at once.

The platform may evaluate whether generated content is distinguishable from comparable human-created content when that is an explicit product requirement. Such evidence is conditional on the tested sample and must not be presented as proof of authorship, authenticity, or provenance.

## Reason

The original brief began with text-level evaluation and treated voice/vision through text artifacts. The maintainer has since clarified that the product vision is end-to-end evaluation of cross-modal systems and arbitrary agent architectures, including component diagnostics and generated-artifact discrimination. A text-only boundary would exclude the intended product use.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| Retain text-only evaluation from the original brief | Smallest scope and simplest data contracts | Does not support the clarified goal of evaluating multimodal systems end to end |
| **Expand to cross-modal, end-to-end evaluation through task-specific adapters** | Covers full-system and stage-level evidence while keeping the core replaceable | Requires careful evidence contracts, modality-specific metrics, and staged delivery; no claim of universal coverage |
| Build every modality and architecture into one universal evaluator | Broad apparent coverage | Forces incompatible assumptions into one interface and creates a large, brittle scope |

## Consequences

- User stories and milestones cover the complete evaluation path, component stages, and modality-specific evidence.
- Stage results share case, run, version, and dependency identifiers so stage diagnostics can be read alongside final task outcomes.
- Statistical interpretation remains task- and design-specific. Component correlations locate likely failure points but do not establish causal responsibility without an intervention or controlled design.
- The modular monolith and explicit dependency injection in ADR-0001 remain in force. Add ports for model gateways, tools, modality evaluators, and storage when a real use case and at least one plausible replaceable implementation justify them; do not add a speculative plugin framework or microservices.
- Local-first and zero incremental spend remain in force. Remote providers, hosted execution, publishing, and deployment remain outside the current authorization.
- Generated-content discrimination reports include false-positive risk and evaluation coverage and are not provenance certificates.

## Revisit when

Revisit if the modality-neutral contracts materially obstruct useful evaluations, a target modality cannot be evaluated with defensible evidence, or an enterprise use case requires a new data-residency or deployment boundary.
