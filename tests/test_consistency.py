"""Is an asset's effect consistent across models? (US-47, DR-0051)"""

import json
import random
from math import log, sqrt
from pathlib import Path
from typing import Any

import pytest

from evalid import cli
from evalid.domain.interaction import EffectTest
from evalid.statistics.consistency import (
    dersimonian_laird,
    gail_simon,
    gail_simon_critical,
    q_profile,
    with_intervals,
)
from evalid.statistics.interaction import two_way_rm_anova
from oracles import dl_meta, f_quantile, q_profile_bounds

ROOT = Path(__file__).resolve().parents[1]

# The BCG vaccine trials (Colditz et al. 1994), metafor's dat.bcg: treated positive, treated
# negative, control positive, control negative.
BCG = [
    (4, 119, 11, 128), (6, 300, 29, 274), (3, 228, 11, 209), (62, 13536, 248, 12619),
    (33, 5036, 47, 5761), (180, 1361, 372, 1079), (8, 2537, 10, 619), (505, 87886, 499, 87892),
    (29, 7470, 45, 7232), (17, 1699, 65, 1600), (186, 50448, 141, 27197), (5, 2493, 3, 2338),
    (27, 16886, 29, 17825),
]  # fmt: skip


def _bcg() -> tuple[list[float], list[float]]:
    estimates = [log((a / (a + b)) / (c / (c + d))) for a, b, c, d in BCG]
    variances = [1 / a - 1 / (a + b) + 1 / c - 1 / (c + d) for a, b, c, d in BCG]
    return estimates, variances


@pytest.fixture(autouse=True)
def _no_github_actions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)


# Heterogeneity


def test_cochran_q_and_dersimonian_laird_match_statsmodels_on_bcg() -> None:
    estimates, variances = _bcg()
    result = dersimonian_laird(estimates, variances)
    q, tau2, i2 = dl_meta(estimates, variances)
    assert result.q == pytest.approx(q)
    assert result.q == pytest.approx(152.233, abs=1e-3)  # metafor
    assert result.tau2 == pytest.approx(tau2)
    assert result.tau2 == pytest.approx(0.3088, abs=1e-4)
    assert result.i2 == pytest.approx(i2)
    assert result.df == 12


def test_the_q_profile_interval_matches_root_finding_and_metafor() -> None:
    estimates, variances = _bcg()
    lower, upper = q_profile(estimates, variances, 0.95)
    expected = q_profile_bounds(estimates, variances, 0.95)
    assert (lower, upper) == pytest.approx(expected, rel=1e-6)
    assert (lower, upper) == pytest.approx((0.1197, 1.1115), abs=1e-4)  # metafor confint()


def test_q_profile_bounds_are_zero_when_the_effects_agree_too_well() -> None:
    lower, upper = q_profile([0.10, 0.10001, 0.09999], [0.01, 0.01, 0.01], 0.95)
    assert lower == 0 and upper == 0


@pytest.mark.parametrize("seed", range(5))
def test_q_profile_matches_root_finding_on_generated_data(seed: int) -> None:
    rng = random.Random(seed)
    k = rng.randint(3, 8)
    variances = [rng.uniform(0.001, 0.02) for _ in range(k)]
    estimates = [rng.gauss(0.05, 0.08) + rng.gauss(0, sqrt(v)) for v in variances]
    lower, upper = q_profile(estimates, variances, 0.9)
    assert (lower, upper) == pytest.approx(q_profile_bounds(estimates, variances, 0.9), abs=1e-9)


def test_i2_interval_comes_from_the_tau2_interval() -> None:
    estimates, variances = _bcg()
    result = dersimonian_laird(estimates, variances)
    weights = [1 / v for v in variances]
    typical = (len(weights) - 1) * sum(weights) / (sum(weights) ** 2 - sum(w * w for w in weights))
    assert result.typical_variance == pytest.approx(typical)
    assert result.i2 == pytest.approx((result.q - 12) / result.q)
    lower, upper = q_profile_bounds(estimates, variances, 0.95)
    found = with_intervals(result, estimates, variances, 0.95, True)
    assert found.i2_lower == pytest.approx(lower / (lower + typical), rel=1e-6)
    assert found.i2_upper == pytest.approx(upper / (upper + typical), rel=1e-6)


# Qualitative interaction


@pytest.mark.parametrize(("k", "critical"), [(2, 2.71), (3, 4.23), (4, 5.43), (5, 6.50), (6, 7.48)])
def test_gail_simon_critical_values_match_their_table(k: int, critical: float) -> None:
    assert gail_simon_critical(k, 0.05) == pytest.approx(critical, abs=0.006)


def test_gail_simon_statistic_and_p() -> None:
    estimates = [0.3, -0.25, 0.1]
    errors = [0.1, 0.1, 0.2]
    q_plus, q_minus, statistic, p = gail_simon(estimates, errors)
    assert q_minus == pytest.approx(9 + 0.25)  # positive effects: (0.3/0.1)^2 + (0.1/0.2)^2
    assert q_plus == pytest.approx(6.25)
    assert statistic == pytest.approx(6.25)
    assert p < 0.05
    # No change of sign: the statistic is 0 and p = 1 - 2^-(k-1).
    assert gail_simon([0.3, 0.2, 0.1], errors)[3] == pytest.approx(0.75)


# The same-cases design agrees with DR-0036


def _cube(seed: int, models: int, cases: int, spread: float) -> list[list[list[float]]]:
    rng = random.Random(seed)
    effects = [rng.gauss(0.1, spread) for _ in range(models)]
    cube: list[list[list[float]]] = []
    for _ in range(cases):
        base = rng.gauss(0.7, 0.1)
        cube.append([[base + rng.gauss(0, 0.05), base + e + rng.gauss(0, 0.05)] for e in effects])
    return cube


def test_same_cases_tau2_is_the_interaction_variance_and_q_is_the_f() -> None:
    from evalid.statistics.consistency import same_case_heterogeneity

    cube = _cube(1, 4, 30, 0.08)
    differences = [[row[1] - row[0] for row in case] for case in cube]
    interaction = two_way_rm_anova(cube, ("model", "asset"))[2]
    assert isinstance(interaction, EffectTest)
    epsilon = interaction.gg_epsilon
    result = same_case_heterogeneity(differences, 0.95, epsilon)
    k, n = 4, 30
    means = [sum(d[j] for d in differences) / n for j in range(k)]
    grand = sum(means) / k
    ms_model = n * sum((m - grand) ** 2 for m in means) / (k - 1)
    case_means = [sum(d) / k for d in differences]
    residual = sum(
        (d[j] - means[j] - case_means[i] + grand) ** 2
        for i, d in enumerate(differences)
        for j in range(k)
    )
    ms_error = residual / ((k - 1) * (n - 1))
    assert result.tau2 == pytest.approx(max(0.0, (ms_model - ms_error) / n))
    f = ms_model / ms_error
    assert result.q / (k - 1) == pytest.approx(interaction.statistic)
    df1, df2 = epsilon * (k - 1), epsilon * (k - 1) * (n - 1)
    lower = max(0.0, f / f_quantile(0.975, df1, df2) - 1) * ms_error / n
    upper = max(0.0, f / f_quantile(0.025, df1, df2) - 1) * ms_error / n
    assert (result.tau2_lower, result.tau2_upper) == pytest.approx((lower, upper))
    assert result.p_value == pytest.approx(interaction.p_gg)


@pytest.mark.parametrize("seed", range(12))
def test_same_cases_interval_excludes_zero_exactly_when_the_test_rejects(seed: int) -> None:
    from evalid.statistics.consistency import same_case_heterogeneity

    cube = _cube(seed, 3, 12, 0.03 * (seed % 4))
    interaction = two_way_rm_anova(cube, ("model", "asset"))[2]
    assert isinstance(interaction, EffectTest)
    differences = [[row[1] - row[0] for row in case] for case in cube]
    result = same_case_heterogeneity(differences, 0.95, interaction.gg_epsilon)
    assert (result.tau2_lower > 0) == (interaction.p_gg < 0.025)


# Command line


def _run(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, dict[str, Any], str]:
    try:
        code = cli.main([*argv, "--json", "-"])
    except SystemExit as exit_:
        code = exit_.code if isinstance(exit_.code, int) else 2
    out, err = capsys.readouterr()
    return code, json.loads(out) if out.strip() else {}, err


def _csv(path: Path, cube: list[list[list[float]]], same: bool = True) -> Path:
    lines = ["case_id,model,asset,outcome"]
    for i, case in enumerate(cube):
        for j, (without, with_) in enumerate(case):
            case_id = f"c{i}" if same else f"m{j}-c{i}"
            lines.append(f"{case_id},m{j},none,{without:.6f}")
            lines.append(f"{case_id},m{j},skill,{with_:.6f}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


ARGS = ["--factor", "model", "--factor", "asset", "--reference", "none", "--outcome", "number"]


def test_consistency_on_shared_cases(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = _csv(tmp_path / "r.csv", _cube(2, 4, 40, 0.1))
    report = tmp_path / "c.md"
    code, data, err = _run(
        ["consistency", "--data", str(path), *ARGS, "--output", str(report)], capsys
    )
    assert code == 0, err
    result = data["result"]
    assert data["verdict"] is None
    assert result["design"] == "same cases"
    assert [effect["model"] for effect in result["effects"]] == ["m0", "m1", "m2", "m3"]
    assert result["interaction"]["method"].startswith("two-way repeated-measures")
    text = report.read_text(encoding="utf-8")
    assert "intersection-union" in text and "same cases" in text


def test_consistency_on_separate_cases(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = _csv(tmp_path / "r.csv", _cube(3, 5, 30, 0.0), same=False)
    code, data, err = _run(
        ["consistency", "--data", str(path), *ARGS, "--output", str(tmp_path / "c.md")], capsys
    )
    assert code == 0, err
    result = data["result"]
    assert result["design"] == "different cases"
    assert result["interaction"]["method"].startswith("Cochran's Q")
    assert result["heterogeneity"]["i2_upper"] is not None
    assert result["qualitative"]["method"].startswith("Gail and Simon")


def test_no_detected_difference_is_not_read_as_sameness(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _csv(tmp_path / "r.csv", _cube(4, 4, 25, 0.0))
    report = tmp_path / "c.md"
    code, data, err = _run(
        ["consistency", "--data", str(path), *ARGS, "--output", str(report)], capsys
    )
    assert code == 0, err
    found = data["readings"][0]
    assert found["headline"].startswith("No difference")
    claims = (found["headline"] + " " + found["means"]).lower()
    for phrase in ("same", "identical", "equal", "consistent", "no effect on"):
        assert phrase not in claims
    assert found["does_not_mean"].startswith("This does not show")
    assert "up to" in found["does_not_mean"]


def _flat_cube(seed: int) -> list[list[list[float]]]:
    """Every model's mean effect exactly 0.1: the effects agree better than chance."""
    rng = random.Random(seed)
    noise = [[rng.gauss(0, 0.05) for _ in range(3)] for _ in range(20)]
    for j in range(3):
        mean = sum(row[j] for row in noise) / 20
        for row in noise:
            row[j] -= mean
    return [[[0.5, 0.6 + e] for e in row] for row in noise]


def test_a_collapsed_interval_is_not_read_as_an_upper_bound(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _csv(tmp_path / "r.csv", _flat_cube(1))
    code, data, err = _run(
        ["consistency", "--data", str(path), *ARGS, "--output", str(tmp_path / "c.md")], capsys
    )
    assert code == 0, err
    assert data["result"]["heterogeneity"]["tau2_upper"] == 0
    found = data["readings"][0]
    text = " ".join(found[k] for k in ("headline", "means", "does_not_mean"))
    assert "up to 0" not in text and "interval 0 to 0" not in text
    assert "collapses to 0" in found["does_not_mean"]
    assert "not evidence that every model gets the same effect" in found["does_not_mean"]


def test_a_sign_change_names_estimated_signs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rng = random.Random(5)
    cube = [
        [[0.5, 0.5 + effect + rng.gauss(0, 0.05)] for effect in (0.3, 0.25, -0.3)]
        for _ in range(30)
    ]
    path = _csv(tmp_path / "r.csv", cube)
    code, data, err = _run(
        ["consistency", "--data", str(path), *ARGS, "--output", str(tmp_path / "c.md")], capsys
    )
    assert code == 0, err
    qualitative = data["result"]["qualitative"]
    assert qualitative["p_value"] < 0.001
    assert qualitative["positive"] == ["m0", "m1"] and qualitative["negative"] == ["m2"]
    means = data["readings"][0]["means"]
    assert "estimated above 0 on m0, m1 and below 0 on m2" in means


def test_the_intersection_union_p_is_the_larger_bonferroni_side() -> None:
    from evalid.domain.consistency import ModelEffect
    from evalid.statistics.consistency import _intersection_union  # pyright: ignore[reportPrivateUsage]
    from evalid.statistics.distributions import t_two_sided_p

    n = 20
    effects = [
        ModelEffect("a", n, 0.2, 0, 0, 0.01, 0.1, 0.1),
        ModelEffect("b", n, -0.1, 0, 0, 0.01, 0.1, 0.1),
        ModelEffect("c", n, 0.05, 0, 0, 0.01, 0.1, 0.1),
    ]
    found = _intersection_union(effects, n)
    above = min(3 * t_two_sided_p(2.0, n - 1) / 2, 1.0)
    below = min(3 * t_two_sided_p(1.0, n - 1) / 2, 1.0)
    assert found.p_value == pytest.approx(max(above, below))
    untestable = [*effects[:2], ModelEffect("c", n, 0.05, 0.05, 0.05, 0.0, None, None)]
    assert _intersection_union(untestable, n).p_value == pytest.approx(found.p_value)
    flat = [ModelEffect(m, n, d, d, d, 0.0, None, None) for m, d in (("a", 1), ("b", -1), ("c", 1))]
    assert _intersection_union(flat, n).p_value == 1.0


def test_two_models_are_pointed_to_the_interaction(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _csv(tmp_path / "r.csv", _cube(5, 2, 20, 0.1))
    code, data, _ = _run(
        ["consistency", "--data", str(path), *ARGS, "--output", str(tmp_path / "c.md")], capsys
    )
    assert code == 2
    assert "repeated-measures" in data["error"]["message"]


def test_pass_fail_is_flagged_approximate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rng = random.Random(6)
    lines = ["case_id,model,asset,outcome"]
    for i in range(40):
        for j, rate in enumerate((0.6, 0.7, 0.5)):
            lines += [
                f"c{i},m{j},none,{'pass' if rng.random() < rate else 'fail'}",
                f"c{i},m{j},skill,{'pass' if rng.random() < rate + 0.1 else 'fail'}",
            ]
    path = tmp_path / "r.csv"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    argv = [*ARGS[:-1], "pass-fail"]
    code, data, err = _run(
        ["consistency", "--data", str(path), *argv, "--output", str(tmp_path / "c.md")], capsys
    )
    assert code == 0, err
    assert any("approximate" in note for note in data["result"]["notes"])


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (["--factor", "model"], "two factors"),
        (["--reference", "nope"], "nope"),
        (["--confidence", "2"], "--confidence"),
    ],
)
def test_bad_options_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], change: list[str], message: str
) -> None:
    path = _csv(tmp_path / "r.csv", _cube(7, 3, 20, 0.1))
    argv = ["--outcome", "number", "--factor", "model", "--factor", "asset", "--reference", "none"]
    if change[0] == "--factor":
        argv = ["--outcome", "number", "--factor", "model", "--reference", "none"]
    elif change[0] == "--reference":
        argv[-1] = change[1]
    else:
        argv += change
    code, data, _ = _run(
        ["consistency", "--data", str(path), *argv, "--output", str(tmp_path / "c.md")], capsys
    )
    assert code == 2
    assert message in data["error"]["message"]


# What ran: the matrix read from one Promptfoo export (US-20, DR-0050)

SECRET = "sk-canary-0000-should-never-appear"  # noqa: S105 - a planted canary, not a secret


def _matrix(path: Path, cached: int = 0) -> Path:
    rng = random.Random(9)
    providers = [
        {"id": "ollama:chat:phi4-mini", "label": "phi4"},
        {"id": "openai:chat:gpt-x", "label": "hosted"},
        {"id": "file://C:/secret/place/provider.py", "label": "custom"},
    ]
    rows: list[dict[str, Any]] = []
    for c in range(30):
        for p, provider in enumerate(providers):
            for prompt in (0, 1):
                success = rng.random() < 0.6 + 0.1 * prompt * (p + 1)
                rows.append(
                    {
                        "testCase": {"metadata": {"case_id": f"t{c}"}},
                        "provider": provider,
                        "promptIdx": 2 * p + prompt,
                        "promptId": f"p{prompt}",
                        "success": success,
                        "score": 1.0 if success else 0.0,
                        "latencyMs": 10,
                        "response": {"output": "x", "cached": len(rows) < cached},
                        "gradingResult": {"pass": success},
                    }
                )
    config = {
        "providers": [
            {"id": "ollama:chat:phi4-mini", "config": {"temperature": 0, "seed": 7}},
            {"id": "openai:chat:gpt-x", "config": {"apiKey": SECRET, "temperature": 0.2}},
            {"id": "file://C:/secret/place/provider.py"},
        ]
    }
    document = {
        "evalId": "e",
        "config": config,
        "metadata": {"promptfooVersion": "0.127.0"},
        "results": {"version": 3, "timestamp": "2026-12-22T10:00:00.000Z", "results": rows},
    }
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


FACTORS = ("provider", "prompt")
MATRIX = ["--factor", "provider", "--factor", "prompt", "--reference", "prompt 1"]


def test_the_matrix_records_what_ran(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = _matrix(tmp_path / "matrix.json", cached=4)
    report = tmp_path / "c.md"
    argv = ["consistency", "--promptfoo", str(path), *MATRIX, "--outcome", "pass-fail"]
    code, data, err = _run([*argv, "--output", str(report)], capsys)
    assert code == 0, err
    sources = {s["provider"]: s for s in data["result"]["sources"]}
    assert sources["phi4"]["provider_id"] == "ollama:chat:phi4-mini"
    assert (sources["phi4"]["temperature"], sources["phi4"]["seed"]) == (0, 7)
    assert sources["phi4"]["tool_version"] == "0.127.0"
    assert sources["phi4"]["evaluated_at"] == "2026-12-22T10:00:00.000Z"
    assert sources["phi4"]["rows"] == 60
    assert sum(s["cached_rows"] for s in sources.values()) == 4
    assert sources["custom"]["provider_id"] is None  # a path is not echoed
    assert any("cache" in w for w in data["result"]["warnings"])
    text = report.read_text(encoding="utf-8") + json.dumps(data)
    assert SECRET not in text and "secret/place" not in text
    assert "ollama:chat:phi4-mini" in report.read_text(encoding="utf-8")


def test_example_configs_use_only_local_models() -> None:
    import re

    configs = [
        *ROOT.glob("examples/**/promptfooconfig*.yaml"),
        *ROOT.glob("evals/**/promptfooconfig*.yaml"),
    ]
    assert configs
    for config in configs:
        text = config.read_text(encoding="utf-8")
        block = re.search(r"^providers:\s*\n((?:[ \t]+.*\n|\s*\n)*)", text, re.M)
        assert block, config
        items = re.findall(r"^[ \t]*-[ \t]+(?:id:[ \t]*)?([^\s{]+)", block.group(1), re.M)
        assert items, config
        for provider in (item.strip("\"'") for item in items):
            assert provider.startswith("ollama:") or provider in ("echo", "exec:"), provider
        if "exec:" in block.group(1):  # only the repo's own offline deterministic provider
            assert "exec: uv run --offline --no-sync python -m evalid.eval_provider" in text


def _config_matrix(path: Path, providers: list[dict[str, Any]], config: list[Any]) -> Path:
    rows = [
        {
            "testCase": {"metadata": {"case_id": f"t{c}"}},
            "provider": provider,
            "promptIdx": 2 * position + prompt,
            "promptId": f"p{prompt}",
            "success": (c + prompt) % 3 > 0,
            "score": 1.0,
            "response": {"output": "x"},
        }
        for c in range(6)
        for position, provider in enumerate(providers)
        for prompt in (0, 1)
    ]
    document = {"config": {"providers": config}, "results": {"version": 3, "results": rows}}
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_settings_follow_the_label_when_two_providers_share_an_id(tmp_path: Path) -> None:
    from evalid.adapters.promptfoo_json import PromptfooResultsReader

    providers = [{"id": "ollama:chat:a", "label": "a-t0"}, {"id": "ollama:chat:a", "label": "a-t1"}]
    config = [
        {"id": "ollama:chat:a", "label": "a-t0", "config": {"temperature": 0}},
        {"id": "ollama:chat:a", "label": "a-t1", "config": {"temperature": 1.0}},
    ]
    path = _config_matrix(tmp_path / "m.json", providers, config)
    table = PromptfooResultsReader().read(
        ((None, path),), None, ("provider", "prompt"), "pass-fail", None
    )
    assert {s.provider: s.temperature for s in table.sources} == {"a-t0": 0.0, "a-t1": 1.0}
    unlabeled = [{"id": "ollama:chat:a", "config": {"temperature": t}} for t in (0, 1)]
    path = _config_matrix(tmp_path / "n.json", [{"id": "ollama:chat:a"}], unlabeled)
    table = PromptfooResultsReader().read(
        ((None, path),), None, ("provider", "prompt"), "pass-fail", None
    )
    assert [s.temperature for s in table.sources] == [None]  # ambiguous: not guessed


def test_an_unlabeled_path_provider_is_refused_without_echoing_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    providers = [
        {"id": "ollama:chat:a"},
        {"id": "ollama:chat:b"},
        {"id": "file://C:/Users/someone/secret-project/provider.py"},
    ]
    path = _config_matrix(tmp_path / "m.json", providers, [])
    argv = ["consistency", "--promptfoo", str(path), *MATRIX, "--outcome", "pass-fail"]
    code, data, err = _run([*argv, "--output", str(tmp_path / "c.md")], capsys)
    assert code == 2
    assert "label" in err
    assert "secret-project" not in json.dumps(data) + err and "someone" not in err


@pytest.mark.parametrize(
    "value",
    [
        "ollama:chat:phi4-mini",
        "ollama:chat:llama3.1:8b",
        "openai:chat:gpt-4.1-mini",
        "anthropic:messages:claude-sonnet-4-5-20250929",
        "huggingface:text-generation:meta-llama/Llama-3.1-8B",
        "echo",
    ],
)
def test_ordinary_provider_ids_are_shown(value: str) -> None:
    from evalid.adapters.promptfoo_json import safe_provider_id

    assert safe_provider_id(value) == value


@pytest.mark.parametrize(
    "value",
    [
        "file://C:/secret/provider.py",
        "C:/Users/someone/p.py",
        "c:/x",
        "Users/someone/secret.py",
        "providers/x.js",
        "providers/secret",
        "someone@laptop:/home/someone/p.py",
        "user:pass@host/v1",
        "sk-proj-abcdef0123456789abcdef",
        "openai:chat:sk-abcdef",
        "javascript:x.js",
        "exec:python run.py",
        "python:provider.py",
        "https://example.test/v1",
        "openai:chat:gpt?api_key=1",
        "ollama:chat:../secret",
        "ollama:chat:abcdefghijklmnopqrstuvwxyz0123",
        "C:\\Users\\someone\\p.py",
        "bedrock:AKIAIOSFODNN7EXAMPLE",
        "vertex:AIzaMADE-UP-FOR-THIS-TEST",
        "c:Users/someone",
        "localhost:11434/api",
        "openai:chat:ghp_abcdefghij",
        "\\\\server\\share\\p.py",
        "~/p.py",
        "./p.py",
        "",
    ],
)
def test_ids_that_may_be_paths_or_credentials_are_not_shown(value: str) -> None:
    from evalid.adapters.promptfoo_json import safe_provider_id

    assert safe_provider_id(value) is None


def test_a_constant_effect_on_separate_cases_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rng = random.Random(3)
    cube = [[[b, b + 0.1] for b in (rng.random(), rng.random(), rng.random())] for _ in range(10)]
    for case in cube:
        case[1][1] += rng.gauss(0, 0.05)
        case[2][1] += rng.gauss(0, 0.05)
    path = _csv(tmp_path / "r.csv", cube, same=False)
    code, _, err = _run(
        ["consistency", "--data", str(path), *ARGS, "--output", str(tmp_path / "c.md")], capsys
    )
    assert code == 2 and "does not vary" in err


def test_huge_outcomes_are_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cube = [[[1e200 * (-1) ** i, -1e200], [1.0, 2.0], [3.0, 4.5]] for i in range(5)]
    path = tmp_path / "r.csv"
    lines = ["case_id,model,asset,outcome"]
    for i, case in enumerate(cube):
        for j, (without, with_) in enumerate(case):
            lines += [f"c{i},m{j},none,{without!r}", f"c{i},m{j},skill,{with_!r}"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    code, _, err = _run(
        ["consistency", "--data", str(path), *ARGS, "--output", str(tmp_path / "c.md")], capsys
    )
    assert code == 2 and "larger than" in err


def test_few_shared_cases_are_warned(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rng = random.Random(8)
    lines = ["case_id,model,asset,outcome"]
    for j in range(3):
        for i in range(20):
            case = f"c{i}" if i < 6 else f"m{j}-c{i}"
            base = rng.random()
            lines += [f"{case},m{j},none,{base}", f"{case},m{j},skill,{base + rng.gauss(0.1, 0.1)}"]
    path = tmp_path / "r.csv"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    code, data, err = _run(
        ["consistency", "--data", str(path), *ARGS, "--output", str(tmp_path / "c.md")], capsys
    )
    assert code == 0, err
    assert any(w.startswith("Only 6 of 48 cases") for w in data["result"]["warnings"])


def test_prompts_are_counted_once_across_providers(tmp_path: Path) -> None:
    """Promptfoo numbers each prompt and provider pair (promptIdx 0..3 for two prompts on two
    providers); the prompt factor must have two levels, by promptId."""
    from evalid.adapters.promptfoo_json import PromptfooResultsReader

    rows = [
        {
            "testCase": {"metadata": {"case_id": f"t{c}"}},
            "provider": {"id": f"ollama:chat:{model}", "label": model},
            "promptIdx": 2 * m + prompt,
            "promptId": ("aaa", "bbb")[prompt],
            "success": (c + prompt) % 3 > 0,
            "score": 1.0,
        }
        for c in range(4)
        for m, model in enumerate(("x", "y"))
        for prompt in (0, 1)
    ]
    path = tmp_path / "m.json"
    path.write_text(json.dumps({"results": {"version": 3, "results": rows}}), encoding="utf-8")
    table = PromptfooResultsReader().read(((None, path),), None, FACTORS, "pass-fail", None)
    assert sorted({o.levels for o in table.observations}) == [
        ("x", "prompt 1"),
        ("x", "prompt 2"),
        ("y", "prompt 1"),
        ("y", "prompt 2"),
    ]


def test_two_providers_with_one_name_are_refused_not_averaged(tmp_path: Path) -> None:
    from evalid.adapters.promptfoo_json import PromptfooResultsReader

    same = [{"id": "ollama:chat:a"}, {"id": "ollama:chat:a"}]  # say, temperature 0 and 1
    path = _config_matrix(tmp_path / "m.json", same, [])
    with pytest.raises(ValueError, match="share the name 'ollama:chat:a'"):
        PromptfooResultsReader().read(((None, path),), None, FACTORS, "pass-fail", None)


def test_several_providers_without_prompt_ids_are_refused(tmp_path: Path) -> None:
    from evalid.adapters.promptfoo_json import PromptfooResultsReader

    path = _config_matrix(
        tmp_path / "m.json", [{"id": "ollama:chat:a"}, {"id": "ollama:chat:b"}], []
    )
    document = json.loads(path.read_text(encoding="utf-8"))
    for row in document["results"]["results"]:
        del row["promptId"]
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(ValueError, match="promptId"):
        PromptfooResultsReader().read(((None, path),), None, FACTORS, "pass-fail", None)


@pytest.mark.parametrize("scale", [1e100, 1e-170])
def test_results_scale_with_the_outcome(scale: float, tmp_path: Path) -> None:
    from evalid.adapters.results_csv import CsvResultsReader
    from evalid.domain.consistency import ConsistencySetup
    from evalid.statistics.consistency import StatisticalConsistencyAnalyzer

    def run(factor: float, same: bool) -> Any:
        cube = [[[v * factor for v in pair] for pair in case] for case in _cube(6, 3, 15, 0.1)]
        lines = ["case_id,model,asset,outcome"]
        for i, case in enumerate(cube):
            for j, (without, with_) in enumerate(case):
                case_id = f"c{i}" if same else f"m{j}-c{i}"
                lines += [f"{case_id},m{j},none,{without!r}", f"{case_id},m{j},skill,{with_!r}"]
        path = tmp_path / f"r{factor}{same}.csv"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        table = CsvResultsReader().read(path, ("model", "asset"), "number", "value")
        return StatisticalConsistencyAnalyzer().analyze(
            table, ConsistencySetup("model", "asset", "none")
        )

    for same in (True, False):
        base, scaled = run(1.0, same), run(scale, same)
        assert scaled.interaction.p_value == pytest.approx(base.interaction.p_value, rel=1e-6)
        assert scaled.heterogeneity.tau2 == pytest.approx(
            base.heterogeneity.tau2 * scale**2, rel=1e-6
        )
        assert scaled.effects[0].difference == pytest.approx(base.effects[0].difference * scale)


def test_two_shared_cases_are_refused_clearly(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rng = random.Random(4)
    lines = ["case_id,model,asset,outcome"]
    for j in range(3):
        for i in range(12):
            case = f"c{i}" if i < 2 else f"m{j}-c{i}"
            base = rng.random()
            lines += [f"{case},m{j},none,{base}", f"{case},m{j},skill,{base + rng.gauss(0.1, 0.1)}"]
    path = tmp_path / "r.csv"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    code, _, err = _run(
        ["consistency", "--data", str(path), *ARGS, "--output", str(tmp_path / "c.md")], capsys
    )
    assert code == 2 and "at least 3" in err


def test_huynh_feldt_never_falls_below_greenhouse_geisser() -> None:
    from evalid.statistics.repeated_measures import huynh_feldt_epsilon

    for gg in (0.5, 0.5000000001, 0.34, 0.9):
        assert gg <= huynh_feldt_epsilon(gg, 2, 3) <= 1.0
    assert huynh_feldt_epsilon(0.8, 30, 4) == pytest.approx(
        min(1.0, (30 * 3 * 0.8 - 2) / (3 * (29 - 3 * 0.8)))
    )


def test_a_low_confidence_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = _csv(tmp_path / "r.csv", _cube(2, 3, 20, 0.1))
    code, _, err = _run(
        [
            "consistency",
            "--data",
            str(path),
            *ARGS,
            "--confidence",
            "0.2",
            "--output",
            str(tmp_path / "c.md"),
        ],
        capsys,
    )
    assert code == 2 and "at least 0.5" in err
