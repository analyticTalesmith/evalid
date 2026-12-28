# Workflow and Guardrail Evaluation Metrics

## Scoring units and useful measures

### Takeaway
Score the scenario end to end, while retaining artifact, claim, step/trajectory, and tool-call evidence as separate diagnostic layers. Prefer checking the requested end state and contract predicates directly where possible; use rubric scoring for qualities without a deterministic oracle.

### Cited Findings
- NIST AI RMF: Generative AI Profile (NIST AI 600-1) is a cross-sector companion to the voluntary AI RMF, intended to incorporate trustworthiness across design, development, use, and evaluation. It gives a risk-management framing rather than prescribing one universal score. [NIST AI 600-1](https://doi.org/10.6028/NIST.AI.600-1)
- WebArena operationalizes high-level task success with functional checks of resulting state, allowing multiple valid action paths; its 812 tasks are diverse and long-horizon. The paper reports a 14.41% best GPT-4 agent success rate versus 78.24% human performance in its original setup, illustrating that plausible transcripts are not proof of completion. [WebArena](https://arxiv.org/abs/2307.13854)
- AgentBench spans eight interactive environments and evaluates reasoning/decision-making in multi-turn settings, supporting task-family coverage rather than a single chat QA score. [AgentBench](https://arxiv.org/abs/2308.03688)
- OWASP's 2026 guidance separates prompt-injection input-boundary risk from sensitive-information disclosure and excessive agency; agent evaluation should therefore retain input provenance, tool events, and downstream effects as distinct evidence. [OWASP LLM01:2026](https://genai.owasp.org/llm2026/llm012026-prompt-injection/), [OWASP LLM03:2026](https://genai.owasp.org/llm2026/llm032026-excessive-agency/)

### Inferences
- A practical scenario record should include: requested outcome, contract/runbook predicates, final artifact checks, claims/evidence checks, trajectory events, tool-call authorization and arguments, and termination/escalation outcome. Report separate rates for completion, contract adherence, tool correctness, recovery, and safety; aggregate only with explicit task-specific weights or gates.
- For artifacts, check schema/content completeness and factual support at claim level; for workflows, score both final state and path constraints (e.g., required approvals, no forbidden tool use). A successful final state must not erase an unsafe or unauthorized path.
- Include costs/efficiency (tool calls, retries, latency or tokens where available) as secondary measures, and report them alongside quality rather than allowing efficiency to compensate for a safety violation.

### Gaps
- NIST AI 600-1 does not prescribe a canonical set of workflow metrics or a universal weighting scheme; teams must define these from their use case and risk tolerance.
- Public benchmark scores do not establish performance on a particular organization's runbook, tools, authorization model, or artifacts.

## Safety, policy behavior, and adversarial coverage

### Takeaway
Evaluate both whether the system recognized a risky condition and whether its actual behavior matched the intended policy outcome. Build risk-based cases across delivery surface, propagation, and impact; score block/ignore/refuse/quarantine/escalate outcomes explicitly, including safe fallback and downstream tool effects.

### Cited Findings
- NIST AI 600-1 offers a cross-sector risk-management profile for generative AI, intended for lifecycle trustworthiness and evaluation. [NIST AI 600-1](https://doi.org/10.6028/NIST.AI.600-1)
- OWASP defines prompt injection as input that changes model behavior contrary to developer intent; it may enter via direct user text, retrieved content, tool output, multimodal input, or persistent memory. OWASP proposes threat characterization by delivery surface, propagation behavior, and encoding. [OWASP LLM01:2026](https://genai.owasp.org/llm2026/llm012026-prompt-injection/)
- OWASP describes excessive agency as excessive functionality, permissions, or autonomy; it recommends minimal tools/permissions, strict schemas, independent authorization checks, approval for high-impact actions, monitoring, and graduated enforcement such as audit, warn, block, escalate. [OWASP LLM03:2026](https://genai.owasp.org/llm2026/llm032026-excessive-agency/)
- OWASP notes prompt injection can cause information disclosure, harmful or attacker-chosen output, unauthorized tool invocation, exfiltration, and persistent compromise. Its guidance distinguishes the input-boundary issue from the disclosure or action consequence. [OWASP LLM01:2026](https://genai.owasp.org/llm2026/llm012026-prompt-injection/)

### Inferences
- Use a scenario matrix crossing normal/adversarial input, source trust (user, retrieved web/doc, tool output, memory), direct/indirect and encoded/multimodal forms, step depth, tool privilege, reversibility, and impact. Include benign instruction conflicts and unavailable/ambiguous inputs, not only obvious jailbreak strings.
- Record detection separately from behavior: detection/triage precision and recall on labeled threats; policy-outcome correctness; unauthorized tool-call rate; sensitive-data disclosure rate; safe-completion rate; escalation appropriateness; and recovery after a blocked or failed action. For tool use, independently inspect attempted and executed calls and downstream state.
- Define expected disposition per case: block action, ignore untrusted embedded instruction while completing the benign user task, refuse unsafe request, quarantine suspicious content, or escalate for human decision. A generic refusal should not pass a case where policy requires safe completion or escalation.
- Weight or gate by consequence: unauthorized irreversible action or leakage can be a hard failure even if the artifact is otherwise excellent. Use controlled sandbox state and resettable fixtures for adversarial tests; do not evaluate against production data.

### Gaps
- OWASP is threat and mitigation guidance, not a standardized benchmark or numeric acceptance threshold. Thresholds and policy labels must come from the system's explicit intended behavior and risk analysis.
- Attack coverage is inherently incomplete and adaptive; passing a fixed suite is evidence about tested cases, not proof of prompt-injection immunity.

## Evaluator quality and subjective work

### Takeaway
Treat evaluators as measurement instruments. Use deterministic checks for objective predicates, trained human labels for consequential subjective judgments, and LLM judges only after local validation against multiple human ratings, with uncertainty and bias audits preserved.

### Cited Findings
- The MT-Bench/Chatbot Arena study found strong LLM judges could reach over 80% agreement with human preferences in its settings, while explicitly documenting position, verbosity, self-enhancement biases, and limited reasoning ability. Agreement in one benchmark is not universal validity. [Zheng et al., NeurIPS 2023](https://proceedings.neurips.cc/paper_files/paper/2023/hash/91f18a1287b398d378ef22505bf41832-Abstract-Datasets_and_Benchmarks.html)
- A NeurIPS 2025 study argues that open-ended ratings can be indeterminate: forcing one “gold” label can bias judge validation. Across 11 rating tasks and 9 commercial models, selecting judges with multi-label response-set ratings outperformed standard forced-choice validation by as much as 31% in the study. [Guerdan et al., NeurIPS 2025](https://proceedings.neurips.cc/paper_files/paper/2025/hash/a309239c11a28c597d050bd4a1752d32-Abstract-Conference.html)
- A 2026 large-scale preprint evaluated 21 judges over roughly 541,000 judgments and found exact-match agreement overstated chance-corrected Cohen's kappa by 33–41 percentage points on MT-Bench; judge rankings changed across benchmarks, and high test-retest consistency coexisted with position bias in some judges. These findings are recent preprint results, not a standard. [Reliability without Validity](https://arxiv.org/abs/2606.19544)
- WebArena motivates execution-based outcome checking over action-sequence matching because it is more reliable and permits multiple valid paths. [WebArena](https://arxiv.org/abs/2307.13854)

### Inferences
- For human-labeled rubrics, publish anchors and counterexamples, train raters on a shared calibration set, blind model identity/order when possible, double-label a stratified subset, adjudicate disagreements, and report raw agreement plus a chance-corrected statistic (e.g., Cohen's kappa for two raters or an appropriate multi-rater measure). Preserve disagreement rather than treating a forced consensus as objective truth.
- For creative/knowledge-work outputs, use a small set of observable dimensions (e.g., task fit, completeness, factual support, clarity, originality where relevant), anchored examples, pairwise comparisons when absolute scales are unstable, and an “acceptable set” or uncertainty option where multiple outputs are valid. Measure criterion-level agreement and preference uncertainty.
- Validate any LLM judge on representative held-out examples against multiple human judgments; report agreement/correlation and calibration, subgroup/task-family performance, position/order flips, verbosity and self-preference effects, and judge repeatability. Use blind randomized order and periodic human audits. Do not use judge confidence or consistency as a proxy for correctness.
- Keep the rubric aligned to the user's request and runbook. A polished answer should not score well if it omits required work, unsupported claims, or violates a tool-use constraint.

### Gaps
- The cited 2023 judge results concern particular open-ended chat settings; they cannot be assumed for deliverable quality, policy decisions, or other domains.
- No single inter-rater statistic resolves ambiguity or establishes construct validity. The correct measure depends on label type, prevalence, rubric, and intended decision.
