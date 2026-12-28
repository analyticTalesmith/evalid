"""The catalogue of analyses and the designs each fits (US-18, DR-0031).

To add an analysis: build it, then add an AnalysisEntry naming the values it accepts on the
dimensions it depends on. Tests fail if the entry overlaps another, leaves a design
uncovered, or names a command the CLI lacks.
"""

from evalid.domain.guidance import AnalysisEntry, Choice, Dimension

DIMENSIONS: tuple[Dimension, ...] = (
    Dimension(
        "question",
        "--question",
        "What do you want to know?",
        (
            Choice("compare", "you want to know whether versions or groups differ on an outcome"),
            Choice(
                "classifier",
                "you want to know how well a classifier's predictions match reference labels",
            ),
            Choice(
                "repeatability",
                "you want to know how much one configuration's results vary when it is run "
                "again on the same cases",
            ),
            Choice(
                "consistency",
                "you want to know whether one prompt, skill or workflow helps every model by "
                "the same amount",
            ),
            Choice(
                "drift",
                "you want to know whether scheduled runs of a fixed suite have shifted or "
                "trended over time",
            ),
            Choice(
                "holdout",
                "an agent is tuning a prompt, skill or workflow on your eval cases and you want "
                "a verdict it could not have tuned to",
            ),
        ),
    ),
    Dimension(
        "outcome",
        "--outcome",
        "What is recorded for each case?",
        (
            Choice("pass-fail", "each case passes or fails"),
            Choice(
                "categories",
                "each case falls in one of several categories (for example resolved, "
                "escalated, refused)",
            ),
            Choice("number", "each case has a number (a score, latency, cost or rating)"),
        ),
    ),
    Dimension(
        "prediction",
        "--prediction",
        "What does the classifier output?",
        (
            Choice("labels", "the classifier outputs a label"),
            Choice(
                "scores",
                "it outputs a score where higher means more likely positive, but not a probability",
            ),
            Choice("probabilities", "it outputs a probability that the case is positive"),
        ),
    ),
    Dimension(
        "focus",
        "--focus",
        "What do you need to know about the classifier?",
        (
            Choice(
                "errors",
                "you want to see which mistakes it makes: true and false positives, true and "
                "false negatives",
            ),
            Choice("ranking", "you want to know how well it ranks positives above negatives"),
            Choice(
                "threshold",
                "you want to choose a cut-off, given what a false negative and a false "
                "positive cost",
            ),
            Choice(
                "calibration",
                "you want to know whether its probabilities can be taken at face value",
            ),
        ),
    ),
    Dimension(
        "versions",
        "--versions",
        "How many versions of the classifier are you evaluating?",
        (
            Choice("1", "you are evaluating one classifier"),
            Choice("2", "you are comparing two versions on the same cases"),
        ),
    ),
    Dimension(
        "grouping",
        "--grouping",
        "What are the groups?",
        (
            Choice("versions", "the groups are versions of a system (prompts, models, settings)"),
            Choice(
                "subgroups",
                "the groups are subgroups of the cases in one run (for example user segments "
                "or languages)",
            ),
            Choice(
                "counterfactual",
                "the groups are variants of the same cases that differ only in one attribute",
            ),
        ),
    ),
    Dimension(
        "groups",
        "--groups",
        "How many groups (or versions) are compared?",
        (
            Choice("two", "two groups are compared"),
            Choice("three-or-more", "three or more groups are compared"),
        ),
    ),
    Dimension(
        "same-cases",
        "--same-cases",
        "Were the same cases measured in every group?",
        (
            Choice("yes", "the same cases were measured in every group"),
            Choice("no", "each group has its own cases"),
        ),
    ),
    Dimension(
        "repeats",
        "--repeats",
        "Does each case have one independent result?",
        (
            Choice("none", "each case has one result and the cases are independent of each other"),
            Choice("runs", "each case was run several times (promptfoo --repeat)"),
            Choice(
                "clusters",
                "several cases come from one source (a user, conversation or document)",
            ),
        ),
    ),
)


def _needs(**values: str | tuple[str, ...]) -> tuple[tuple[str, frozenset[str]], ...]:
    """requires= from keyword arguments; underscores in names become hyphens."""
    return tuple(
        (name.replace("_", "-"), frozenset((value,) if isinstance(value, str) else value))
        for name, value in values.items()
    )


_INDEPENDENT = (
    "Cases are independent of each other: no two come from one conversation, user or document."
)

COMPARISONS: tuple[AnalysisEntry, ...] = (
    AnalysisEntry(
        key="paired-pass-fail",
        title="Paired pass/fail comparison (exact McNemar test and a paired pass-rate interval)",
        requires=_needs(
            question="compare",
            outcome="pass-fail",
            grouping="versions",
            groups="two",
            same_cases="yes",
            repeats="none",
        ),  # fmt: skip
        supported=True,
        why="Both versions answered the same cases, so each case is its own control: only the "
        "cases where the versions disagree carry evidence about a difference. The paired "
        "analysis uses that, and is more sensitive than comparing two separate pass rates.",
        assumptions=(
            "The cases are matched by case_id in both exports.",
            _INDEPENDENT,
            "If you declare a margin (--margin), declare it before looking at the results.",
        ),
        command="evalid compare --baseline BASELINE.json --candidate CANDIDATE.json "
        "[--margin 0.05]",
        commands=("compare",),
        stories="US-01, US-15",
    ),
    AnalysisEntry(
        key="paired-pass-fail-repeated",
        title=(
            "Paired pass/fail comparison with repeated runs "
            "(paired t interval on per-case pass rates)"
        ),
        requires=_needs(
            question="compare",
            outcome="pass-fail",
            grouping="versions",
            groups="two",
            same_cases="yes",
            repeats="runs",
        ),  # fmt: skip
        supported=True,
        why="Both versions answered the same cases several times. The runs of one case are "
        "not independent evidence, so each case's runs are averaged into one pass rate, the "
        "interval is a paired t interval on the per-case differences, and cases that flip "
        "between runs are reported as flaky.",
        assumptions=(
            "Every run of a case shares its case_id, prompt and provider.",
            _INDEPENDENT,
            "With fewer than 20 cases no verdict is given.",
        ),
        command="evalid compare --baseline BASELINE.json --candidate CANDIDATE.json --repeated",
        commands=("compare",),
        stories="US-13, US-15",
    ),
    AnalysisEntry(
        key="independent-pass-fail",
        title="Independent comparison of pass rates (chi-squared or exact test)",
        requires=_needs(
            question="compare",
            outcome="pass-fail",
            grouping="versions",
            same_cases="no",
            repeats="none",
        ),  # fmt: skip
        supported=True,
        why="Each version answered its own cases, so the groups are independent. The question "
        "is whether the pass rate differs between them: a groups x outcomes table, tested "
        "with chi-squared, or an exact test when counts are small.",
        assumptions=(
            "Each case appears once, in one group.",
            _INDEPENDENT,
            "The groups' cases are comparable (for example drawn from the same pool).",
        ),
        command="evalid categorical --data OUTCOMES.csv --group A --group B "
        "(columns unit_id, group, outcome = pass or fail)",
        commands=("categorical",),
        stories="US-34",
    ),
    AnalysisEntry(
        key="subgroup-disparity",
        title="Subgroup disparity (pass rates against a reference subgroup, four-fifths screen)",
        requires=_needs(
            question="compare", outcome="pass-fail", grouping="subgroups", repeats="none"
        ),
        supported=True,
        why="The groups are subgroups of one run, so the question is whether some subgroups "
        "pass less often than a reference subgroup. Each is compared with the reference by "
        "difference and ratio, with the four-fifths screen used in adverse-impact analysis.",
        assumptions=(
            "Each case's subgroup is in its metadata.",
            _INDEPENDENT,
            "The p-values are adjusted for the number of subgroups (Holm); the intervals and "
            "the four-fifths screen are not.",
        ),
        command="evalid disparity --run RUN.json --attribute ATTRIBUTE --reference GROUP",
        commands=("disparity",),
        stories="US-43",
    ),
    AnalysisEntry(
        key="counterfactual-fairness",
        title="Counterfactual fairness (paired variants that change one attribute)",
        requires=_needs(
            question="compare", outcome="pass-fail", grouping="counterfactual", repeats="none"
        ),
        supported=True,
        why="Each base case was run in variants that differ only in one attribute, so any "
        "change in outcome between variants is attributable to that attribute. Variants are "
        "compared pairwise with a reference variant, within a declared margin.",
        assumptions=(
            "Variants share a base case ID and differ only in the declared attribute.",
            "Declare the margin before looking at the results.",
        ),
        command="evalid fairness --run RUN.json --reference VARIANT [--margin 0.05]",
        commands=("fairness",),
        stories="US-42",
    ),
    AnalysisEntry(
        key="paired-pass-fail-many",
        title="Pass/fail on the same cases in three or more versions (Cochran's Q, pairwise "
        "McNemar)",
        requires=_needs(
            question="compare",
            outcome="pass-fail",
            grouping="versions",
            groups="three-or-more",
            same_cases="yes",
            repeats=("none", "runs"),
        ),  # fmt: skip
        supported=True,
        why="Three or more versions answered the same cases, so each case is a block. "
        "Cochran's Q tests whether the pass rates differ at all, using only the cases whose "
        "outcome changes between versions; pairwise exact McNemar tests, Holm-adjusted, then "
        "say which versions differ. With several runs per case, each case's share of runs "
        "passed is compared instead, by repeated-measures ANOVA and Friedman's test.",
        assumptions=(
            "Every version ran on the same case IDs; a case missing a version is left out and "
            "counted.",
            _INDEPENDENT,
            "Choose the reference version (--reference) before looking at the results; without "
            "one, every pair is compared and adjusted for.",
        ),
        command="evalid repeated-measures --promptfoo LEVEL=RUN.json (once per version) "
        "--file-factor model --factor model --outcome pass-fail [--reference LEVEL], or "
        "--data RESULTS.csv --factor model --outcome pass-fail",
        commands=("repeated-measures",),
        stories="US-15, US-20",
    ),
    AnalysisEntry(
        key="independent-categories",
        title="Independent comparison of categorical outcomes (chi-squared or exact test, "
        "Cramer's V)",
        requires=_needs(question="compare", outcome="categories", same_cases="no", repeats="none"),
        supported=True,
        why="Each group has its own cases and each case falls in one category, so the question "
        "is whether the distribution over categories differs between groups.",
        assumptions=("Each case appears once, in one group.", _INDEPENDENT),
        command="evalid categorical --data OUTCOMES.csv --group A --group B [--group C]",
        commands=("categorical",),
        stories="US-34",
    ),
    AnalysisEntry(
        key="paired-categories",
        title="Categorical outcomes on the same cases",
        requires=_needs(
            question="compare", outcome="categories", same_cases="yes", repeats=("none", "runs")
        ),
        supported=False,
        why="The same cases were classified under each condition, so the groups are not "
        "independent. Tests that compare category shares on the same cases (Stuart-Maxwell, "
        "Bowker) are not available yet.",
        workaround="Turn the category of interest into pass/fail (in that category or not) "
        "and compare two versions with `evalid compare` (--repeated if each case ran "
        "several times); for three or more versions, compare each with a baseline as for "
        "pass/fail and adjust with Holm's method.",
        commands=("compare",),
        stories="US-34",
    ),
    AnalysisEntry(
        key="paired-means",
        title="Paired comparison of means (paired t-test, Hedges' g)",
        requires=_needs(
            question="compare",
            outcome="number",
            groups="two",
            same_cases="yes",
            repeats=("none", "runs"),
        ),  # fmt: skip
        supported=True,
        why="Both groups measured the same cases, so each case's difference is the evidence; "
        "pairing removes the variation between cases. Several runs of a case in Promptfoo "
        "exports are averaged, because the case is the unit of analysis.",
        assumptions=(
            "The differences are roughly normal, or numerous enough for their mean to be; "
            "skewed metrics (latency, cost) are flagged.",
            _INDEPENDENT,
            "With repeated runs: Promptfoo exports are averaged per case for you; with a CSV "
            "(--data), average each case's runs first, because a unit measured twice in one "
            "group is refused.",
        ),
        command="evalid means --baseline BASELINE.json --candidate CANDIDATE.json "
        "--metric score|latency|cost, or --data VALUES.csv --group A --group B --design paired",
        commands=("means",),
        stories="US-35",
    ),
    AnalysisEntry(
        key="independent-means",
        title="Independent comparison of two means (Welch's t-test, Hedges' g)",
        requires=_needs(
            question="compare", outcome="number", groups="two", same_cases="no", repeats="none"
        ),
        supported=True,
        why="Each group has its own cases, so the groups are independent. Welch's test does not "
        "assume the groups vary equally.",
        assumptions=(
            "Each group's values are roughly normal, or numerous enough for their mean to be.",
            _INDEPENDENT,
        ),
        command="evalid means --data VALUES.csv --group A --group B --design independent",
        commands=("means",),
        stories="US-35",
    ),
    AnalysisEntry(
        key="independent-anova",
        title="Comparison of three or more independent means (Welch's ANOVA, eta squared)",
        requires=_needs(
            question="compare",
            outcome="number",
            groups="three-or-more",
            same_cases="no",
            repeats="none",
        ),  # fmt: skip
        supported=True,
        why="Three or more groups each have their own cases. Welch's ANOVA tests whether the "
        "group means are all equal without assuming equal spreads; it does not say which "
        "groups differ.",
        assumptions=(
            "Each group's values are roughly normal, or numerous enough for their mean to be.",
            _INDEPENDENT,
            "Pairs to compare afterwards are chosen before seeing the results, or adjusted "
            "for all pairs.",
        ),
        command="evalid anova --data VALUES.csv --group A --group B --group C",
        commands=("anova",),
        stories="US-36",
    ),
    AnalysisEntry(
        key="repeated-means",
        title="Repeated-measures comparison of three or more means (RM ANOVA, Greenhouse-Geisser; "
        "Friedman)",
        requires=_needs(
            question="compare",
            outcome="number",
            groups="three-or-more",
            same_cases="yes",
            repeats=("none", "runs"),
        ),  # fmt: skip
        supported=True,
        why="The same cases were measured under every condition, a repeated-measures design: "
        "each case is its own control. Repeated-measures ANOVA, with the Greenhouse-Geisser "
        "correction, tests whether the condition means differ; Friedman's test, beside it, "
        "makes no normality assumption. Pairwise paired t-tests, Holm-adjusted, say which "
        "differ. `evalid anova` must not be used: it assumes each group has its own "
        "cases.",
        assumptions=(
            "Every condition ran on the same case IDs; a case missing a condition is left out "
            "and counted. Repeated runs of a case are averaged.",
            _INDEPENDENT,
            "Choose the reference condition (--reference) before looking at the results; "
            "without one, every pair is compared and adjusted for.",
        ),
        command="evalid repeated-measures --data RESULTS.csv --factor model --outcome "
        "number --metric NAME [--reference LEVEL], or --promptfoo LEVEL=RUN.json (once per "
        "condition) --file-factor model --factor model --outcome number --metric "
        "score|latency|cost",
        commands=("repeated-measures",),
        stories="US-35, US-36, US-20",
    ),
    AnalysisEntry(
        key="compare-runs",
        title="Several runs per case for this comparison",
        requires=_needs(question="compare", repeats="runs"),
        supported=False,
        why="This design's analysis needs one result per case, and runs of one case are not "
        "independent evidence.",
        workaround="Summarise each case's runs into one number: its pass rate, its mean, or "
        "(for categories) the share of runs in the category of interest. Then compare those "
        "per-case numbers by design. If each group has its own cases (independent versions or "
        "subgroups): `evalid means --design independent` for two groups, "
        "`evalid anova` for more. If the groups share cases (counterfactual variants): "
        "`evalid means --design paired` for each variant against the reference, "
        "adjusted with Holm's method; never `anova`, which assumes separate cases.",
        commands=("means", "anova"),
        fallback=True,
    ),
    AnalysisEntry(
        key="compare-clusters",
        title="Clustered cases",
        requires=_needs(question="compare", repeats="clusters"),
        supported=False,
        why="Cases that share a source (a user, conversation or document) are not independent, "
        "so treating them as independent overstates the evidence. Methods that model "
        "clustering are not available yet.",
        workaround="Summarise each cluster into one number: its pass rate, its mean, or (for "
        "categories) the share of its cases in the category of interest. Then compare "
        "clusters as the units, by design. If the same clusters appear in every group: "
        "`evalid means --design paired` (for three or more groups, each against a "
        "baseline, adjusted with Holm's method); never `anova`, which assumes separate "
        "clusters. If each group has its own clusters: `evalid means --design "
        "independent` for two groups, `evalid anova` for more.",
        commands=("means", "anova"),
        fallback=True,
    ),
)

_TASK_ASSUMPTION = (
    "The task is declared, not inferred: --task binary with exactly two classes and the "
    "positive one named (--positive), or --task multiclass with three or more classes, one per "
    "case. Output that is not a declared class counts as an incorrect, invalid prediction. A "
    "hand-off answer is declared with --reject-label (coverage and selective accuracy), and an "
    "out-of-scope answer with --unknown-label (unknown detection and known-class accuracy)."
)

CLASSIFIERS: tuple[AnalysisEntry, ...] = (
    AnalysisEntry(
        key="classification-errors",
        title="Classification errors of two versions (paired accuracy, confusion matrices, "
        "per-class rates)",
        requires=_needs(
            question="classifier",
            prediction="labels",
            focus="errors",
            versions="2",
            repeats="none",
        ),  # fmt: skip
        supported=True,
        why="With labels, the evidence is the confusion matrix: true positives, false negatives, "
        "false positives and true negatives for each class. The accuracy difference gets an "
        "exact McNemar test and a paired interval; sensitivity and false-positive rate show "
        "which error changed for each class; d-prime and criterion c separate how well the "
        "classes are told apart from a tendency to predict a class.",
        assumptions=(
            _TASK_ASSUMPTION,
            "Each case has a reference label (metadata.actual_label) and one predicted label.",
            "PPV (precision) depends on how common each class is in the suite.",
            _INDEPENDENT,
        ),
        command="evalid classification compare --baseline BASELINE.json "
        "--candidate CANDIDATE.json --task binary --classes A,B --positive A",
        commands=("classification compare",),
        stories="US-06",
    ),
    AnalysisEntry(
        key="single-classification-errors",
        title="Classification errors of one classifier (confusion matrix, accuracy, kappa, MCC, "
        "per-class rates)",
        requires=_needs(
            question="classifier",
            prediction="labels",
            focus="errors",
            versions="1",
            repeats="none",
        ),  # fmt: skip
        supported=True,
        why="With labels, the evidence is the confusion matrix: true positives, false negatives, "
        "false positives and true negatives. Accuracy is set against the no-information rate "
        "(always predicting the commonest class); Cohen's kappa and MCC measure agreement "
        "beyond chance; each class gets sensitivity, specificity, PPV and NPV with exact "
        "intervals, and a multiclass task gets macro and weighted averages.",
        assumptions=(
            _TASK_ASSUMPTION,
            "Each case has a reference label (metadata.actual_label) and one predicted label.",
            "PPV (precision) depends on how common each class is in the suite.",
            _INDEPENDENT,
        ),
        command="evalid classification report --run RUN.json "
        "--task binary --classes A,B --positive A",
        commands=("classification report",),
        stories="US-06",
    ),
    AnalysisEntry(
        key="labels-have-no-scores",
        title="Ranking, thresholds or calibration from labels",
        requires=_needs(
            question="classifier",
            prediction="labels",
            focus=("ranking", "threshold", "calibration"),
        ),  # fmt: skip
        supported=False,
        why="A label has no score to rank cases by, to cut at a threshold, or to check against "
        "observed frequencies.",
        impossible=True,
        workaround="Have the classifier output a score or probability, or analyse its errors "
        "(--focus errors).",
        commands=("classification report",),
        stories="US-06, US-07",
    ),
    AnalysisEntry(
        key="ranking",
        title="Ranking quality (ROC AUC with a DeLong interval, average precision)",
        requires=_needs(
            question="classifier",
            prediction=("scores", "probabilities"),
            focus="ranking",
            versions="1",
            repeats="none",
        ),  # fmt: skip
        supported=True,
        why="The question is how well the scores separate positives from negatives over every "
        "possible cut-off: the chance a random positive outscores a random negative (AUC), "
        "and precision across recall. It does not choose a threshold.",
        assumptions=(
            "Each case has a reference label and a numeric score.",
            "Average precision depends on how common positives are in the suite.",
            _INDEPENDENT,
        ),
        command="evalid roc --run RUN.json --positive LABEL",
        commands=("roc",),
        stories="US-07",
    ),
    AnalysisEntry(
        key="threshold",
        title="A cut-off by error-cost profile (false negatives and false positives at each "
        "threshold)",
        requires=_needs(
            question="classifier",
            prediction=("scores", "probabilities"),
            focus=("threshold", "errors"),
            versions="1",
            repeats="none",
        ),  # fmt: skip
        supported=True,
        why="A scored classifier makes errors only once a cut-off is chosen, and the right "
        "cut-off depends on what a false negative costs compared with a false positive. The "
        "analysis proposes a threshold for each declared error-cost profile and shows the false "
        "negatives and false positives each costs.",
        assumptions=(
            "Each case has a reference label and a numeric score.",
            "A threshold chosen on the same cases is optimistic; test it on held-out cases "
            "(--holdout).",
            "Declare the error-cost profile before looking at the results.",
        ),
        command="evalid threshold --run RUN.json --positive LABEL "
        "--profile must-never-miss|must-never-falsely-flag|balanced [--holdout HOLDOUT.json]",
        commands=("threshold",),
        stories="US-07, US-39",
    ),
    AnalysisEntry(
        key="calibration",
        title="Probability calibration (Brier score, log loss, calibration curve and slope)",
        requires=_needs(
            question="classifier",
            prediction="probabilities",
            focus="calibration",
            versions="1",
            repeats="none",
        ),  # fmt: skip
        supported=True,
        why="The question is whether a stated probability can be taken at face value: of the "
        "cases given 0.8, do about 80% turn out positive? That is calibration, a different "
        "property from ranking: a classifier can rank perfectly and still be overconfident.",
        assumptions=(
            "Each case has a reference label and a probability on a declared scale.",
            _INDEPENDENT,
        ),
        command="evalid calibration --run RUN.json --positive LABEL",
        commands=("calibration",),
        stories="US-41",
    ),
    AnalysisEntry(
        key="scores-are-not-probabilities",
        title="Calibration of scores that are not probabilities",
        requires=_needs(question="classifier", prediction="scores", focus="calibration"),
        impossible=True,
        supported=False,
        why="Calibration asks whether a probability matches observed frequencies, so it needs "
        "probabilities. A score only orders cases: check its ranking (--focus ranking) or "
        "choose a threshold (--focus threshold).",
        workaround="Use the score's ranking (`evalid roc`) or a threshold "
        "(`evalid threshold`). Turning scores into probabilities (recalibration) is "
        "ticketed.",
        commands=("roc", "threshold"),
        stories="US-07, US-41",
    ),
    AnalysisEntry(
        key="scored-versions",
        title="Two versions of a scored classifier",
        requires=_needs(
            question="classifier",
            prediction="scores",
            focus=("errors", "ranking", "threshold"),
            versions="2",
            repeats="none",
        ),  # fmt: skip
        supported=False,
        why="Comparing two scored classifiers on the same cases needs a paired test of their "
        "ranking (a paired AUC test), which is not available yet.",
        workaround="Analyse each version on its own (`evalid roc` or `evalid "
        "threshold`) and compare the intervals descriptively, or compare their labels at a "
        "fixed threshold with `evalid classification compare`.",
        commands=("roc", "threshold", "classification compare"),
        stories="US-07",
    ),
    AnalysisEntry(
        key="probability-versions",
        title="Two versions of a probabilistic classifier",
        requires=_needs(
            question="classifier", prediction="probabilities", versions="2", repeats="none"
        ),
        supported=False,
        why="Comparing two probabilistic classifiers on the same cases needs paired tests of "
        "their ranking (a paired AUC test) or calibration, which are not available yet.",
        workaround="Analyse each version on its own (`evalid roc`, `evalid "
        "threshold` or `evalid calibration`) and compare the intervals descriptively, "
        "or compare their labels at a fixed threshold with `evalid classification "
        "compare`.",
        commands=("roc", "threshold", "calibration", "classification compare"),
        stories="US-07, US-41",
    ),
    AnalysisEntry(
        key="classifier-repeats",
        title="Several runs per case, or clustered cases, for a classifier",
        requires=_needs(question="classifier", repeats=("runs", "clusters")),
        supported=False,
        why="These analyses need one prediction per independent case. Runs of one case, or "
        "cases from one source, are not independent evidence.",
        workaround="Keep one run per case (or one case per source), or wait for "
        "dependence-aware classification methods (ticketed).",
        fallback=True,
    ),
)

STABILITY: tuple[AnalysisEntry, ...] = (
    AnalysisEntry(
        key="repeatability",
        title="Run-to-run repeatability of one configuration (agreement share, Fleiss' kappa; "
        "within-case SD, ICC(1))",
        requires=_needs(question="repeatability"),
        supported=True,
        why="One configuration run several times on the same cases shows its own noise: which "
        "cases are unstable, and how large a difference between two versions could come from "
        "rerunning alone. Runs of a case are exchangeable, so the design is one-way.",
        assumptions=(
            "The runs of a case are exchangeable: run order does not matter (no caching or "
            "warm-up effect).",
            "Pass, fail and label outcomes have the same number of runs for every case.",
        ),
        command="evalid repeatability --run RUNS.json [--metric outcome|score|latency|cost], "
        "or --data RUNS.csv --scale nominal|numeric",
        commands=("repeatability",),
        stories="US-45",
    ),
    AnalysisEntry(
        key="drift",
        title="Drift across scheduled runs (XmR and EWMA charts; Mann-Kendall with Hamed-Rao "
        "correction, Sen's slope)",
        requires=_needs(question="drift"),
        supported=True,
        why="A fixed suite rerun on a schedule shows whether a hosted model changed. Control "
        "limits come from the baseline's run-to-run spread, because every run uses the same "
        "cases; the EWMA catches small sustained shifts and the trend test slow drift.",
        assumptions=(
            "Every run uses the same cases and computes its summary the same way.",
            "The baseline period was stable and is declared before looking at later runs.",
        ),
        command="evalid drift --data SERIES.csv --baseline-runs N",
        commands=("drift",),
        stories="US-46",
    ),
    AnalysisEntry(
        key="consistency",
        title="Asset effect consistency across models (per-model effects; asset x model "
        "interaction; between-model SD with a Q-profile interval; sign-change test)",
        requires=_needs(question="consistency"),
        supported=True,
        why="Whether a prompt or skill can be configured once for several models is a question "
        "about how much its effect varies between them, not about whether it is significant "
        "on each. The between-model standard deviation answers it in the outcome's units.",
        assumptions=(
            "Three or more models, each run with and without the asset.",
            "On shared cases, the effects are correlated and the case is a block; on separate "
            "cases, the effects are independent estimates.",
        ),
        command="evalid consistency --data RESULTS.csv --factor model --factor asset "
        "--reference without --outcome pass-fail|number",
        commands=("consistency",),
        stories="US-47",
    ),
    AnalysisEntry(
        key="holdout",
        title="Sealed holdout with attempt counting (development attempts; holdout verdicts at "
        "a Bonferroni-adjusted confidence)",
        requires=_needs(question="holdout"),
        supported=True,
        why="The best of many variants tried on the same cases overstates its improvement. A "
        "verdict from cases the agent never tuned on removes that bias, and counting the "
        "verdicts bounds the chance that any of them is a false improvement.",
        assumptions=(
            "The suite's cases are split once, before tuning, and the agent tunes on "
            "development cases only.",
            "Each candidate given a verdict was chosen without looking at earlier holdout "
            "verdicts.",
            "Sealing is for honest use: anyone with the files can read the held-out cases.",
        ),
        command="evalid holdout split --run SUITE --fraction 0.3 --max-verdicts 1, then "
        "evalid holdout attempt and evalid holdout verdict --baseline BASE --candidate CAND",
        commands=("holdout split", "holdout attempt", "holdout verdict"),
        stories="US-71, US-72",
    ),
)

CATALOG: tuple[AnalysisEntry, ...] = COMPARISONS + CLASSIFIERS + STABILITY
