"""Evaluation kinds: what claim each check makes and what it must record (US-19, DR-0012)."""

from collections import Counter
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True, slots=True)
class EvalKindSpec:
    kind: str
    claim: str
    reference_evidence: str
    unit: str
    aggregation: str
    assumptions: str
    analysis: str
    required_text: tuple[str, ...] = ()
    required_number: tuple[str, ...] = ()
    judged: bool = False  # may use a model-graded assertion

    @property
    def fields(self) -> frozenset[str]:
        return frozenset((*self.required_text, *self.required_number))


EVAL_KIND_CATALOG: tuple[EvalKindSpec, ...] = (
    EvalKindSpec(
        kind="exact",
        claim="The output equals a known correct answer.",
        reference_evidence="The expected value in the Promptfoo assertion.",
        unit="One case: pass or fail.",
        aggregation="Pass rate with a Wilson interval; paired comparison of two versions.",
        assumptions="One correct answer exists, compared after any stated normalisation.",
        analysis="evalid compare; evalid gate.",
    ),
    EvalKindSpec(
        kind="constraint",
        claim="The output never violates a stated rule.",
        reference_evidence="The named rule (metadata.constraint) and a deterministic check.",
        unit="One case: violation or none.",
        aggregation="Violation count with an exact upper bound on the violation rate.",
        assumptions="The rule can be checked deterministically. Zero observed violations "
        "do not establish zero risk.",
        analysis="evalid compare (zero-failure bound); evalid plan zero-failure.",
        required_text=("constraint",),
    ),
    EvalKindSpec(
        kind="threshold",
        claim="A numeric score clears a stated cut-off.",
        reference_evidence="The cut-off (metadata.threshold) on a stated unit (metadata.unit); "
        "the assertion reads the cut-off from metadata so it is stated once.",
        unit="One case: a score on the unit, then within or outside the cut-off.",
        aggregation="Share of cases within the cut-off, and the score distribution.",
        assumptions="The cut-off was set before results. The score is meaningful on its unit.",
        analysis="evalid compare (pass/fail against the fixed cut-off). "
        "evalid threshold and roc apply only to scored classifiers whose cases carry "
        "metadata.actual_label; they propose cut-offs from results, which this kind does not.",
        required_text=("unit",),
        required_number=("threshold",),
    ),
    EvalKindSpec(
        kind="construct",
        claim="A defined quality, measured by a stated procedure.",
        reference_evidence="The construct (metadata.construct) and how it is measured "
        "(metadata.operationalization).",
        unit="One case: a score on the operationalization.",
        aggregation="Distribution of scores; between two runs, the paired score difference "
        "with an interval.",
        assumptions="The operationalization captures the construct; that needs validity "
        "evidence, which this platform does not yet produce.",
        analysis="evalid compare (paired score difference between two runs). No "
        "single-run analysis yet; validity evidence is rung 3.",
        required_text=("construct", "operationalization"),
    ),
    EvalKindSpec(
        kind="rubric",
        claim="A judge applies written criteria to the output.",
        reference_evidence="A versioned rubric (metadata.rubric).",
        unit="One case: a rubric score or verdict.",
        aggregation="Scores per criterion; agreement with human labels before the judge is "
        "trusted.",
        assumptions="No deterministic check covers the quality (metadata.deterministic_gap "
        "says why). The judge is calibrated against humans (rung 3).",
        analysis="None yet: per-kind analysis and judge calibration are planned.",
        required_text=("rubric", "deterministic_gap"),
        judged=True,
    ),
    EvalKindSpec(
        kind="pairwise",
        claim="One output is preferred over another on a stated criterion.",
        reference_evidence="The criterion (metadata.comparison).",
        unit="One comparison: win, loss or tie.",
        aggregation="Win rate with an interval, ties reported separately.",
        assumptions="Order effects must be controlled by swapping positions; Promptfoo's "
        "select-best does not swap, and never returns a tie. Preferences are not assumed "
        "transitive. A model judge needs a stated reason (metadata.deterministic_gap).",
        analysis="None yet: per-kind analysis is planned.",
        required_text=("comparison", "deterministic_gap"),
        judged=True,
    ),
)
SPECS = {spec.kind: spec for spec in EVAL_KIND_CATALOG}

# Promptfoo assertion types graded by a model (a "not-" prefix negates and is stripped first).
MODEL_GRADED_ASSERTIONS = frozenset(
    {
        "llm-rubric",
        "select-best",
        "g-eval",
        "factuality",
        "answer-relevance",
        "context-faithfulness",
        "context-recall",
        "context-relevance",
        "conversation-relevance",
        "search-rubric",
        "pi",
        "classifier",
    }
)


def is_model_graded(assertion_type: str) -> bool:
    name = assertion_type.removeprefix("not-")
    return name in MODEL_GRADED_ASSERTIONS or name.startswith("model-graded")


def fields_for(kind: object) -> frozenset[str]:
    """The metadata keys a declared kind needs; none for an unknown kind."""
    spec = SPECS.get(kind) if isinstance(kind, str) else None
    return spec.fields if spec is not None else frozenset()


@dataclass(frozen=True, slots=True)
class KindDeclaration:
    """One row's declared kind (raw; None when absent), its kind's metadata, assertion types."""

    case_id: str
    kind: object
    fields: tuple[tuple[str, object], ...]
    assertion_types: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class KindCheckResult:
    counts: tuple[tuple[str, int], ...]  # catalog order, kinds present only
    problems: tuple[str, ...]

    @property
    def mixed(self) -> bool:
        return len(self.counts) > 1


def check_declarations(declarations: tuple[KindDeclaration, ...]) -> KindCheckResult:
    problems: list[str] = []
    seen: Counter[str] = Counter()
    first: dict[str, KindDeclaration] = {}
    for declaration in declarations:
        earlier = first.get(declaration.case_id)
        if earlier is None:
            first[declaration.case_id] = declaration
        elif earlier != declaration:
            problems.append(
                f"Case {declaration.case_id!r} appears more than once with different kind "
                "declarations or assertions. Repeated rows must declare the same thing."
            )
    for declaration in first.values():
        kind = _check_one(declaration, problems)
        if kind is not None:
            seen[kind] += 1
    counts = tuple((spec.kind, seen[spec.kind]) for spec in EVAL_KIND_CATALOG if seen[spec.kind])
    return KindCheckResult(counts=counts, problems=tuple(problems))


def _check_one(declaration: KindDeclaration, problems: list[str]) -> str | None:
    case = declaration.case_id
    choices = ", ".join(SPECS)
    if declaration.kind is None:
        problems.append(f"Case {case!r} has no metadata.eval_kind. Declare one of: {choices}.")
        return None
    spec = SPECS.get(declaration.kind) if isinstance(declaration.kind, str) else None
    if spec is None:
        problems.append(
            f"Case {case!r}: metadata.eval_kind must be one of: {choices} "
            f"(found {_describe(declaration.kind)})."
        )
        return None
    fields = dict(declaration.fields)
    for name in spec.required_text:
        value = fields.get(name)
        if not isinstance(value, str) or not value.strip():
            problems.append(f"Case {case!r} ({spec.kind}) needs metadata.{name} as non-empty text.")
    for name in spec.required_number:
        if name not in fields:
            problems.append(f"Case {case!r} ({spec.kind}) needs metadata.{name}.")
        elif not _finite_number(fields[name]):
            problems.append(
                f"Case {case!r} ({spec.kind}): metadata.{name} must be a finite number."
            )
    judged = sorted({t for t in declaration.assertion_types if is_model_graded(t)})
    if judged and not spec.judged:
        problems.append(
            f"Case {case!r} is declared {spec.kind} but uses a model-graded assertion "
            f"({', '.join(judged)}). Declare it rubric or pairwise and state "
            "metadata.deterministic_gap, or use a deterministic assertion."
        )
    return spec.kind


def _finite_number(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return isfinite(float(value))
    except OverflowError:
        return False


def _describe(value: object) -> str:
    if isinstance(value, str):
        return repr(value) if value.strip() else "blank text"
    return f"a {type(value).__name__}"
