"""US-18 analysis guidance (DR-0031): the catalogue's structural checks, the story's
scenarios, and the advise command."""

import re
from itertools import product

import pytest

from evalid.cli import main
from evalid.domain.analysis_catalog import CATALOG, DIMENSIONS
from evalid.domain.guidance import Advice, advise

# CLI commands that are not a comparison or classifier analysis, so need no entry yet.
# Any other command must be named by a supported entry (DR-0031).
NOT_IN_CATALOGUE = {
    "run", "agreement", "reliability", "preference", "generalizability", "item-analysis",
    "validity", "invariance", "irt", "dif", "bias", "label", "corrected-rate", "judge",
    "kinds", "gate", "plan", "advise", "mcp", "badge", "comment", "baseline", "review"}  # fmt: skip


def _cli_commands(capsys: pytest.CaptureFixture[str]) -> set[str]:
    with pytest.raises(SystemExit):
        main(["--help"])
    usage = capsys.readouterr().out
    return set(usage[usage.index("{") + 1 : usage.index("}")].split(","))


def _advise(**design: str) -> Advice:
    return advise({k.replace("_", "-"): v for k, v in design.items()}, DIMENSIONS, CATALOG)


def _key(**design: str) -> str:
    advice = _advise(**design)
    assert advice.entry is not None, advice
    return advice.entry.key


def test_every_complete_design_settles_exactly_one_entry() -> None:
    names = [d.name for d in DIMENSIONS]
    reached: set[str] = set()
    for values in product(*[[c.value for c in d.choices] for d in DIMENSIONS]):
        advice = advise(dict(zip(names, values, strict=True)), DIMENSIONS, CATALOG)
        assert advice.kind != "needs-information" and advice.entry is not None
        reached.add(advice.entry.key)
    assert reached == {e.key for e in CATALOG}


def test_entries_name_only_known_dimensions_and_values() -> None:
    choices = {d.name: {c.value for c in d.choices} for d in DIMENSIONS}
    assert len({e.key for e in CATALOG}) == len(CATALOG)
    for entry in CATALOG:
        for name, accepted in entry.requires:
            assert accepted <= choices[name], (entry.key, name)
        assert bool(entry.command) == entry.supported, entry.key
        assert bool(entry.workaround) != entry.supported, entry.key


def test_every_named_command_exists_in_the_cli() -> None:
    named = {c for e in CATALOG for c in e.commands}
    for command in named:
        with pytest.raises(SystemExit) as exit_:
            main([*command.split(), "--help"])
        assert exit_.value.code == 0, command
    for entry in CATALOG:
        if entry.supported:
            assert any(entry.command.startswith(f"evalid {c} ") for c in entry.commands), entry.key


def test_every_analysis_command_has_an_entry(capsys: pytest.CaptureFixture[str]) -> None:
    named = {c.split()[0] for e in CATALOG if e.supported for c in e.commands}
    assert _cli_commands(capsys) - NOT_IN_CATALOGUE == named


def test_every_flag_an_entry_names_exists(capsys: pytest.CaptureFixture[str]) -> None:
    for entry in CATALOG:
        text = f"{entry.command} {entry.workaround}"
        flags = set(re.findall(r"(?<![\w-])--[a-z][a-z-]*", text))
        helps = ""
        # Workarounds may also point back to advise's own flags.
        for command in (*entry.commands, "advise"):
            with pytest.raises(SystemExit):
                main([*command.split(), "--help"])
            helps += capsys.readouterr().out
        for flag in flags:
            assert flag in helps, (entry.key, flag)


@pytest.mark.parametrize(
    ("design", "key"),
    [
        (dict(question="compare", outcome="pass-fail", grouping="versions", groups="two",
              same_cases="yes", repeats="none"), "paired-pass-fail"),
        (dict(question="compare", outcome="pass-fail", grouping="versions", groups="two",
              same_cases="yes", repeats="runs"), "paired-pass-fail-repeated"),
        (dict(question="compare", outcome="pass-fail", grouping="versions",
              groups="three-or-more", same_cases="no", repeats="none"), "independent-pass-fail"),
        (dict(question="compare", outcome="pass-fail", grouping="subgroups", repeats="none"),
         "subgroup-disparity"),
        (dict(question="compare", outcome="pass-fail", grouping="counterfactual",
              repeats="none"), "counterfactual-fairness"),
        (dict(question="compare", outcome="categories", same_cases="no", repeats="none"),
         "independent-categories"),
        (dict(question="compare", outcome="number", groups="two", same_cases="yes",
              repeats="none"), "paired-means"),
        (dict(question="compare", outcome="number", groups="two", same_cases="no",
              repeats="none"), "independent-means"),
        (dict(question="compare", outcome="number", groups="three-or-more", same_cases="no",
              repeats="none"), "independent-anova"),
        (dict(question="compare", outcome="number", groups="three-or-more", same_cases="yes",
              repeats="none"), "repeated-means"),
        (dict(question="compare", outcome="pass-fail", grouping="versions",
              groups="three-or-more", same_cases="yes", repeats="none"),
         "paired-pass-fail-many"),
        (dict(question="classifier", prediction="labels", focus="errors", versions="2",
              repeats="none"), "classification-errors"),
        (dict(question="classifier", prediction="labels", focus="errors", versions="1",
              repeats="none"), "single-classification-errors"),
        (dict(question="classifier", prediction="scores", focus="ranking", versions="1",
              repeats="none"), "ranking"),
        (dict(question="classifier", prediction="probabilities", focus="threshold",
              versions="1", repeats="none"), "threshold"),
        (dict(question="classifier", prediction="scores", focus="errors", versions="1",
              repeats="none"), "threshold"),
        (dict(question="classifier", prediction="probabilities", focus="calibration",
              versions="1", repeats="none"), "calibration"),
    ],
)  # fmt: skip
def test_supported_designs_get_their_storys_analysis(design: dict[str, str], key: str) -> None:
    advice = _advise(**design)
    assert advice.kind == "recommended"
    assert advice.entry is not None and advice.entry.key == key
    assert advice.entry.command.startswith("evalid ")
    assert advice.entry.assumptions


def test_score_discrimination_is_told_apart_from_probability_calibration() -> None:
    base = dict(question="classifier", versions="1", repeats="none")
    assert _key(**base, prediction="scores", focus="ranking") == "ranking"
    assert _key(**base, prediction="probabilities", focus="calibration") == "calibration"
    scores = _advise(**base, prediction="scores", focus="calibration")
    assert scores.kind == "unsupported" and scores.entry is not None
    assert scores.entry.impossible and "needs probabilities" in scores.entry.why
    alternatives = {a.meaning: a for a in scores.alternatives}
    probability = alternatives["it outputs a probability that the case is positive"]
    assert probability.entry.key == "calibration"
    assert probability.pending == ()


def test_scores_cannot_be_calibrated_whatever_else_is_known() -> None:
    for versions in ("1", "2", None):
        design = dict(question="classifier", prediction="scores", focus="calibration")
        if versions:
            design["versions"] = versions
        advice = _advise(**design)
        assert advice.entry is not None and advice.entry.key == "scores-are-not-probabilities"
    two = _advise(question="classifier", prediction="probabilities", focus="calibration",
                  versions="2", repeats="none")  # fmt: skip
    assert two.entry is not None and two.entry.key == "probability-versions"


@pytest.mark.parametrize("outcome", ["number", "pass-fail"])
def test_same_cases_with_repeated_runs_never_point_to_anova(outcome: str) -> None:
    advice = _advise(
        question="compare", outcome=outcome, grouping="versions", groups="three-or-more",
        same_cases="yes", repeats="runs",
    )  # fmt: skip
    assert advice.entry is not None
    assert advice.entry.key in {"repeated-means", "paired-pass-fail-many"}
    assert advice.entry.command.startswith("evalid repeated-measures ")
    assert "anova --data" not in advice.entry.command


def test_runs_and_cluster_workarounds_depend_on_the_design() -> None:
    for repeats in ("runs", "clusters"):
        advice = _advise(
            question="compare", outcome="pass-fail", grouping="counterfactual", repeats=repeats
        )
        assert advice.entry is not None
        text = advice.entry.workaround
        assert "--design paired" in text and "never `anova`" in text
        assert "--design independent" in text and "categories" in text


@pytest.mark.parametrize(
    ("design", "key"),
    [
        (dict(question="compare", outcome="categories", same_cases="yes", repeats="none"),
         "paired-categories"),
        (dict(question="compare", outcome="number", groups="two", same_cases="no",
              repeats="clusters"), "compare-clusters"),
        (dict(question="compare", outcome="categories", same_cases="no", repeats="runs"),
         "compare-runs"),
        (dict(question="classifier", prediction="labels", focus="errors", versions="2",
              repeats="clusters"), "classifier-repeats"),
    ],
)  # fmt: skip
def test_unsupported_designs_are_explained_with_a_workaround(
    design: dict[str, str], key: str
) -> None:
    advice = _advise(**design)
    assert advice.kind == "unsupported"
    assert advice.entry is not None and advice.entry.key == key
    assert advice.entry.workaround


def test_nothing_known_asks_only_the_question() -> None:
    advice = _advise()
    assert advice.kind == "needs-information"
    assert [d.name for d in advice.questions] == ["question"]


def test_unclear_pairing_and_repeats_are_asked_not_assumed() -> None:
    advice = _advise(question="compare", outcome="number", groups="two")
    assert advice.kind == "needs-information" and advice.entry is None
    assert [d.name for d in advice.questions] == ["same-cases", "repeats"]


def test_only_needed_details_are_asked() -> None:
    advice = _advise(question="classifier", prediction="labels", focus="errors", versions="2")
    assert [d.name for d in advice.questions] == ["repeats"]
    labels = _advise(question="classifier", prediction="labels", focus="calibration")
    assert labels.kind == "unsupported"
    categories = _advise(question="compare", outcome="categories", same_cases="no")
    assert [d.name for d in categories.questions] == ["repeats"]


def test_answers_that_would_change_the_recommendation_are_named() -> None:
    advice = _advise(
        question="compare", outcome="pass-fail", grouping="versions", groups="two",
        same_cases="yes", repeats="none",
    )  # fmt: skip
    changes = {a.meaning: a.entry.key for a in advice.alternatives}
    assert changes["each group has its own cases"] == "independent-pass-fail"
    assert changes["each case was run several times (promptfoo --repeat)"] == (
        "paired-pass-fail-repeated"
    )


def test_invalid_answers_are_refused() -> None:
    with pytest.raises(ValueError, match="not a choice"):
        _advise(question="estimate")
    with pytest.raises(ValueError, match="Unknown design detail"):
        advise({"colour": "red"}, DIMENSIONS, CATALOG)


def test_cli_recommends_with_the_command_and_reasons(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        ["advise", "--question", "compare", "--outcome", "number", "--groups", "4",
         "--same-cases", "no", "--repeats", "none"]
    )  # fmt: skip
    assert code == 0
    printed = capsys.readouterr().out
    assert "Recommended: Comparison of three or more independent means" in printed
    assert "Run: evalid anova" in printed and "Why:" in printed
    assert "Assumes:" in printed and "Would change the recommendation:" in printed


def test_cli_asks_for_missing_details(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["advise", "--question", "compare", "--outcome", "number", "--groups", "2"])
    assert code == 0
    printed = capsys.readouterr().out
    assert "no default is assumed" in printed
    assert "--same-cases yes" in printed and "--repeats runs" in printed
    assert "--outcome" not in printed


def test_cli_refuses_fewer_than_two_groups(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["advise", "--question", "compare", "--groups", "1"])
    assert code == 2
    assert "--groups" in capsys.readouterr().err


def test_an_answer_that_leaves_several_analyses_names_what_it_depends_on() -> None:
    advice = _advise(
        question="compare", outcome="number", groups="three-or-more", same_cases="yes",
        repeats="none",
    )  # fmt: skip
    pending = {a.meaning: a.pending for a in advice.alternatives}
    assert pending["each case passes or fails"] == ("--grouping",)


def test_an_open_alternative_still_names_its_likely_analysis() -> None:
    advice = _advise(question="classifier", prediction="scores", focus="calibration")
    alternatives = {a.meaning: a for a in advice.alternatives}
    probability = alternatives["it outputs a probability that the case is positive"]
    assert probability.entry.key == "calibration"
    assert probability.pending == ("--versions", "--repeats")
