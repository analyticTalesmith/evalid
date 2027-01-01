"""Command-line entry point for local evaluation runs and comparisons."""

import argparse
import contextlib
import io
import itertools
import os
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from fnmatch import fnmatchcase
from pathlib import Path
from typing import TYPE_CHECKING, Any, NoReturn, TextIO, cast

from evalid.composition import (
    create_agreement_service,
    create_anova_service,
    create_baseline_service,
    create_bias_probe_service,
    create_calibration_service,
    create_categorical_service,
    create_classification_comparison_service,
    create_comparison_service,
    create_consistency_service,
    create_corrected_rate_service,
    create_counterfactual_service,
    create_dif_service,
    create_disparity_service,
    create_drift_service,
    create_gate_service,
    create_generalizability_service,
    create_guidance_service,
    create_invariance_service,
    create_irt_service,
    create_item_analysis_service,
    create_judge_calibration_service,
    create_kind_check_service,
    create_labelling_app,
    create_mean_comparison_service,
    create_preference_service,
    create_reliability_service,
    create_repeatability_service,
    create_repeated_measures_service,
    create_review_service,
    create_roc_service,
    create_threshold_service,
    create_validity_service,
    serve_labelling,
)
from evalid.domain.agreement import SCALES
from evalid.domain.analysis import SHOWN_SAFE
from evalid.domain.anova import AnovaSetup
from evalid.domain.bias import (
    CentralTendencyResult,
    MeanDifference,
    PositionResult,
    ProbeSetup,
    VerbosityResult,
)
from evalid.domain.categorical import CategoricalSetup
from evalid.domain.classification import ClassificationDesign
from evalid.domain.consistency import ConsistencySetup
from evalid.domain.dif import DifSetup
from evalid.domain.drift import DriftPending, DriftSetup, check_baseline_runs
from evalid.domain.drift_series import SERIES_METRICS
from evalid.domain.eval_kinds import EVAL_KIND_CATALOG
from evalid.domain.generalizability import GSetup
from evalid.domain.interaction import EffectTest
from evalid.domain.interpretation import PROMPTFOO_BETTER, check_margin, confidence_text
from evalid.domain.irt import IrtSetup
from evalid.domain.item_analysis import ItemSetup
from evalid.domain.labelling import LabellingSetup
from evalid.domain.labels import MAX_LABEL, label_shaped
from evalid.domain.means import MeanSetup
from evalid.domain.plan_cost import CallPlan, PlanCost
from evalid.domain.reliability import ReliabilitySetup
from evalid.domain.repeatability import RepeatabilitySetup
from evalid.domain.results_table import RepeatedSetup, ResultsTable, detection, p_text
from evalid.domain.review import VerdictRules
from evalid.statistics.analyzer import MINIMUM_REPEATED_CASES
from evalid.statistics.bounds import failure_rate_upper_bound
from evalid.statistics.pass_rate import wilson_interval
from evalid.statistics.planning import (
    cases_for_pass_rate_precision,
    cases_for_zero_failure_claim,
    detectable_paired_difference,
    paired_comparison_cases,
    smallest_checkable_margin,
)

if TYPE_CHECKING:
    from evalid.adapters.mcp_server import Tool, ToolArgument
    from evalid.application.drift import DriftService
    from evalid.application.repeated_measures import RepeatedMeasuresService

# Commands import their adapters when they run, so `--help` and every other command start
# quickly (audit S1). Only the composition root chooses adapters.


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments[:1] == ["compare-classification"]:
        _say(
            "compare-classification was replaced by `evalid classification compare`, "
            "which needs the task declared: --task binary|multiclass --classes A,B[,...] and, "
            "for a binary task, --positive (DR-0032).",
            sys.stderr,
        )
        return 2
    parser = build_parser()
    try:
        args = parser.parse_args(arguments)
    except _UsageError as error:
        error.parser.print_usage(sys.stderr)
        _say(f"{error.parser.prog}: error: {error}", sys.stderr)
        _write_usage_error_json(arguments, str(error))
        raise SystemExit(2) from None  # as argparse does, after the JSON is written
    target = getattr(args, "json", None)
    if target is None:
        return _execute(parser, args)
    problem = _json_target_problem(args)
    if problem is not None:
        # Nothing is written: the only place to write would be the refused path.
        _say(f"evalid: {problem}", sys.stderr)
        return 2
    real_stdout = sys.stdout
    human = contextlib.redirect_stdout(sys.stderr) if target == "-" else contextlib.nullcontext()
    with human:
        code = _execute(parser, args)
    try:
        _write_json(args, code, real_stdout)
    except OSError as error:
        _say(f"evalid: --json {target} could not be written ({error.strerror}).", sys.stderr)
        return 2
    except Exception as error:  # noqa: BLE001 - same last line of defence as _execute
        _say(f"evalid: internal error writing --json ({type(error).__name__}).", sys.stderr)
        return 3
    return code


def _execute(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    try:
        _check_output(args)
        if args.command == "run":
            return _run_local_suite(args.output)
        if args.command == "compare":
            return _compare_runs(args)
        if args.command == "classification":
            return _classification(args)
        if args.command == "holdout":
            return _holdout(args)
        if args.command == "plan":
            return _plan(args)
        if args.command == "gate":
            return _gate(args)
        if args.command == "baseline":
            return _baseline_accept(args)
        if args.command == "fairness":
            return _fairness(args)
        if args.command == "disparity":
            return _disparity(args)
        if args.command == "threshold":
            return _threshold(args)
        if args.command == "roc":
            return _roc(args)
        if args.command == "kinds":
            return _kinds(args)
        if args.command == "agreement":
            return _agreement(args)
        if args.command == "judge":
            return _judge(args)
        if args.command == "corrected-rate":
            return _corrected_rate(args)
        if args.command == "label":
            return _label(args)
        if args.command == "review":
            return _review(args)
        if args.command == "reliability":
            return _reliability(args)
        if args.command == "bias":
            return _bias(args)
        if args.command == "preference":
            return _preference(args)
        if args.command == "generalizability":
            return _generalizability(args)
        if args.command == "item-analysis":
            return _item_analysis(args)
        if args.command == "validity":
            return _validity(args)
        if args.command == "dif":
            return _dif(args)
        if args.command == "irt":
            return _irt(args)
        if args.command == "invariance":
            return _invariance(args)
        if args.command == "calibration":
            return _calibration(args)
        if args.command == "categorical":
            return _categorical(args)
        if args.command == "means":
            return _means(args)
        if args.command == "anova":
            return _anova(args)
        if args.command == "repeatability":
            return _repeatability(args)
        if args.command == "drift":
            return _drift(args)
        if args.command == "consistency":
            return _consistency(args)
        if args.command == "repeated-measures":
            return _repeated_measures(args)
        if args.command == "advise":
            return _advise(args)
        if args.command in ("badge", "comment"):
            return _present_result(args)
        if args.command == "mcp":
            _reconfigure_stdio()
            serve_mcp(sys.stdin, sys.stdout, sys.stderr)
            return 0
    except (OSError, RuntimeError, ValueError) as error:
        _say(f"evalid: {error}", sys.stderr)
        args.json_error = ("refused_input", str(error))
        return 2
    except KeyboardInterrupt:
        _say("evalid: Interrupted.", sys.stderr)
        args.json_error = ("interrupted", "Interrupted.")
        return 130
    except Exception as error:  # noqa: BLE001 - the last line of defence (DR-0039)
        # Exit 3, not 1: a crash must never read as a blocked gate. The message names the
        # exception type only, since its text can carry input content.
        message = (
            f"internal error ({type(error).__name__}). This is a bug in "
            "evalid, not in your input; please report it with the command you ran."
        )
        _say(f"evalid: {message}", sys.stderr)
        args.json_error = ("internal_error", message)
        return 3
    parser.error("Select `run` or `compare`.")
    return 2


def _keep(args: argparse.Namespace, result: object) -> None:
    """Keep a command's result for `--json` (DR-0044)."""
    args.json_result = result


def _write_json(args: argparse.Namespace, code: int, stdout: TextIO) -> None:
    """Write the result envelope to the `--json` target once the exit code is known."""
    from evalid.adapters.json_results import envelope, error_envelope

    if getattr(args, "json_unsafe", False):
        return
    command = args.json_command
    error = getattr(args, "json_error", None)
    if error is not None or not hasattr(args, "json_result"):
        kind, message = error or ("no_result", "The command produced no result.")
        data = error_envelope(command, _version(), code, kind, message)
    else:
        data = envelope(command, _version(), code, args.json_result)
    _put_json(args.json, data, stdout)


def _put_json(target: str, data: dict[str, Any], stdout: TextIO) -> None:
    """Write the whole JSON at once, so a failure never leaves part of it behind: escaped to
    ASCII on standard output, whose encoding may not hold every character; UTF-8 in a file,
    whose parent folders are created as a report's are."""
    from evalid.adapters.json_results import render

    if target == "-":
        stdout.write(render(data, ascii_only=True))
        stdout.flush()
        return
    text = render(data, ascii_only=False)
    path = Path(target)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _write_usage_error_json(arguments: list[str], message: str) -> None:
    """A refused command line still gets an error envelope when `--json` was asked for. A file
    target is written only if it is new or holds an earlier envelope: the command line was
    not understood, so the target cannot be checked against the inputs."""
    from evalid.adapters.json_results import error_envelope, is_result_file

    target = _raw_json_target(arguments)
    if target is None:
        return
    command = " ".join(itertools.takewhile(lambda word: not word.startswith("-"), arguments))
    data = error_envelope(command, _version(), 2, "usage_error", message)
    if target != "-":
        path = Path(target)
        if path.is_symlink() or path.is_dir():
            return
        if path.exists():
            try:
                if not is_result_file(path.read_text(encoding="utf-8")):
                    return
            except (OSError, UnicodeDecodeError):
                return
    with contextlib.suppress(OSError):
        _put_json(target, data, sys.stdout)


def _raw_json_target(arguments: list[str]) -> str | None:
    for index, word in enumerate(arguments):
        if word == "--json" and index + 1 < len(arguments):
            return arguments[index + 1]
        if word.startswith("--json="):
            return word.removeprefix("--json=")
    return None


class _UsageError(Exception):
    def __init__(self, message: str, parser: argparse.ArgumentParser) -> None:
        super().__init__(message)
        self.parser = parser


class _Parser(argparse.ArgumentParser):
    """Raises instead of exiting on a bad command line, so `main` can still write the JSON
    error envelope. Subcommand parsers inherit this class."""

    def error(self, message: str) -> NoReturn:
        raise _UsageError(message, self)


def command_parsers(
    parser: argparse.ArgumentParser, path: str = ""
) -> dict[str, argparse.ArgumentParser]:
    """Every runnable command's parser, by its full name (for example "classification compare")."""
    for action in parser._actions:  # noqa: SLF001 - argparse exposes subcommands only here
        choices = cast(object, action.choices)
        if isinstance(choices, dict):
            found: dict[str, argparse.ArgumentParser] = {}
            for name, child in cast(dict[str, argparse.ArgumentParser], choices).items():
                found |= command_parsers(child, f"{path} {name}".strip())
            return found
    return {path: parser}


_NOT_RESULTS = (
    "run",
    "label",
    "mcp",
    "badge",
    "comment",
    "baseline accept",
    "review prepare",
    "review runs",
)
"""Commands that run a suite, serve something, prepare files, present a saved result or keep a
baseline, so have no result of their own to write as JSON. They are not MCP tools either: an
agent that could accept a baseline could make its own regression the standard (DR-0056)."""


_NOT_MCP_TOOLS = (*_NOT_RESULTS, "gate", "holdout split")
"""`gate` writes the paths its config names and the CI's output files, so it is not offered to
agents. `compare` with a margin applies the same rules to new errors, edited cases and
stopped runs (DR-0062), but not critical cases, limits or missing repeats. `holdout split` is
the person's to run once: an agent that could split again could redraw the holdout (DR-0052)."""


def _add_json_options(parser: argparse.ArgumentParser) -> None:
    """Give every command except `run`, `label` and `mcp` a `--json` option (DR-0044)."""
    for path, command in command_parsers(parser).items():
        if path not in _NOT_RESULTS:
            _add_json_option(command, path)


def _add_json_option(parser: argparse.ArgumentParser, path: str) -> None:
    parser.add_argument(
        "--json",
        metavar="PATH",
        help="Also write the result as JSON (schema evalid.result.v2); '-' writes it to "
        "standard output and sends the usual lines to standard error.",
    )
    parser.set_defaults(json_command=path)


def _present_result(args: argparse.Namespace) -> int:
    """`badge` and `comment`: present a saved result, refusing anything else."""
    from evalid.adapters.markdown_text import write_report
    from evalid.adapters.share_outputs import (
        ShareRefused,
        facts_for,
        load_result,
        render_badge_svg,
        render_badge_text,
        render_comment,
    )

    try:
        source = args.result.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        _say(f"evalid: --result {args.result} could not be read ({error}).", sys.stderr)
        return 2
    try:
        envelope = load_result(source)
        facts = facts_for(envelope)
        if args.command == "comment":
            text = render_comment(envelope, facts)
        elif args.format == "text":
            text = render_badge_text(facts)
        else:
            text = render_badge_svg(facts)
    except ShareRefused as error:
        _say(f"evalid: {args.result}: {error}", sys.stderr)
        return 2
    write_report(args.output, text)
    _say(f"Wrote {args.output}", sys.stderr)
    return 0


def serve_mcp(stdin: TextIO, stdout: TextIO, stderr: TextIO) -> None:
    """Serve the analysis commands as MCP tools, with reports confined by the write policy
    (DR-0045)."""
    import json

    from evalid.adapters.json_results import error_envelope, render
    from evalid.adapters.mcp_server import serve
    from evalid.adapters.mcp_write_policy import ReportLedger

    ledger = ReportLedger(Path.cwd())

    def run(argv: list[str]) -> tuple[int, str]:
        output = _report_path(argv)
        if output is not None and (problem := ledger.problem(output)) is not None:
            command = " ".join(itertools.takewhile(lambda w: not w.startswith("-"), argv))
            refused = error_envelope(command, _version(), 2, "refused_input", problem)
            return 2, render(refused, ascii_only=True)
        existed = output is not None and ledger.exists(output)
        staged = ledger.staging_path(output) if output is not None else None
        staging = ["--output", str(staged)] if staged is not None else []
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(stderr):
            try:
                code = main([*argv, *staging, "--json", "-"])
            except SystemExit as error:  # argparse refused the command line
                code = error.code if isinstance(error.code, int) else 2
        if output is None or staged is None:
            return code, printed.getvalue()
        text = printed.getvalue()
        for shown, real in ((str(staged), str(output)), (staged.name, output.name)):
            text = text.replace(shown, real)
            text = text.replace(json.dumps(shown)[1:-1], json.dumps(real)[1:-1])
        if code not in (0, 1):  # a refused or failed command: drop anything it staged
            with contextlib.suppress(OSError):
                staged.unlink()
            return code, text
        problem = ledger.place(output, staged, existed)
        if problem is not None:
            # The analysis ran, and a holdout verdict is already spent: keep the result and
            # say the report was not written, rather than refuse (DR-0045, DR-0052).
            try:
                result = json.loads(text)
            except json.JSONDecodeError:
                command = " ".join(itertools.takewhile(lambda w: not w.startswith("-"), argv))
                refused = error_envelope(command, _version(), 2, "refused_input", problem)
                return 2, render(refused, ascii_only=True)
            result["report_not_written"] = problem
            return code, render(result, ascii_only=True)
        return code, text

    serve(mcp_tools(), run, stdin, stdout, _version())


def _report_path(argv: list[str]) -> Path | None:
    """The report a command line would write, its default included; None if it writes none
    or the command line is refused (the command then reports the usage error itself)."""
    try:
        args = build_parser().parse_args(argv)
    except _UsageError:
        return None
    output = getattr(args, "output", None)
    return output if isinstance(output, Path) else None


def mcp_tools() -> list["Tool"]:
    """One tool per command, its input schema read from the command's options."""
    from evalid.adapters.mcp_server import Tool

    root = build_parser()
    helps = _command_help(root)
    tools: list[Tool] = []
    for path, parser in command_parsers(root).items():
        if path in _NOT_MCP_TOOLS:
            continue
        actions = [
            action
            for action in parser._actions  # noqa: SLF001 - argparse exposes options only here
            if action.dest not in _NOT_MCP_OPTIONS.get(path, ())
        ]
        arguments = tuple(a for action in actions if (a := _tool_argument(action)) is not None)
        names = {action.dest: a.name for action in actions if (a := _tool_argument(action))}
        one_of = tuple(
            tuple(names[action.dest] for action in group._group_actions)  # noqa: SLF001
            for group in parser._mutually_exclusive_groups  # noqa: SLF001
            if group.required
        )
        description = parser.description or helps.get(path) or path
        name = path.replace(" ", "_").replace("-", "_")
        tools.append(Tool(name, tuple(path.split()), description, arguments, one_of))
    return tools


def _command_help(parser: argparse.ArgumentParser, prefix: str = "") -> dict[str, str]:
    """Each command's `help=` text, keyed by its words; argparse keeps it on the parent."""
    found: dict[str, str] = {}
    for action in parser._actions:  # noqa: SLF001
        choices: object = action.choices
        if not isinstance(choices, dict):
            continue
        for choice in cast(list[argparse.Action], getattr(action, "_choices_actions", [])):
            if choice.help:
                found[f"{prefix}{choice.dest}"] = choice.help
        children = cast(dict[str, argparse.ArgumentParser], choices)
        for word, child in children.items():
            found |= _command_help(child, f"{prefix}{word} ")
    return found


_NOT_MCP_OPTIONS = {"drift": ("add_run", "run_at", "scorer")}
"""Adding a run changes the person's series file, which agents may not (DR-0045, DR-0058)."""


def _tool_argument(action: argparse.Action) -> "ToolArgument | None":
    from evalid.adapters.mcp_server import ToolArgument

    if action.dest in ("help", "json", "version") or action.default == argparse.SUPPRESS:
        return None
    option = max(action.option_strings, key=len) if action.option_strings else None
    name = option.lstrip("-") if option else action.dest
    choices = tuple(str(c) for c in action.choices) if action.choices else ()
    description = (action.help or "").replace("%(default)s", str(action.default))
    if action.nargs == 0:
        return ToolArgument(name, option, "boolean", False, description)
    if type(action).__name__ == "_AppendAction":  # argparse's append action is private
        items = "number" if action.type is float else "string"
        return ToolArgument(name, option, "array", action.required, description, choices, items)
    if action.type in (int, _positive):
        return ToolArgument(name, option, "integer", action.required, description, choices)
    if action.type is float:
        return ToolArgument(name, option, "number", action.required, description, choices)
    return ToolArgument(name, option, "string", action.required, description, choices)


def _reconfigure_stdio() -> None:
    """MCP over stdio is UTF-8 JSON, one message per line, on every platform."""
    for stream in (sys.stdin, sys.stdout):
        if isinstance(stream, io.TextIOWrapper):
            # A line that is not UTF-8 decodes with U+FFFD and gets a parse error.
            stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")


def _version() -> str:
    import importlib.metadata  # Only for --version: it costs about 50 ms to import.

    try:
        return importlib.metadata.version("evalid")
    except importlib.metadata.PackageNotFoundError:
        return "unknown (not installed)"


class _VersionAction(argparse.Action):
    """`--version`, reading the installed version only when asked."""

    def __init__(self, option_strings: Sequence[str], dest: str, **kwargs: Any) -> None:
        super().__init__(option_strings, dest, nargs=0, help="Show the version and exit.")

    def __call__(self, parser: argparse.ArgumentParser, *_: object) -> None:
        print(f"{parser.prog} {_version()}")
        parser.exit()


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="evalid",
        description="Run and compare evaluations locally.",
    )
    parser.add_argument("--version", action=_VersionAction)
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser(
        "run",
        help="Run the bundled deterministic Promptfoo suite (needs a checkout of the repository).",
        description=(
            "Run the repository's deterministic Promptfoo suite. This needs a checkout of the "
            "repository with `npm ci` done, run from its root; an installed copy compares "
            "Promptfoo exports made elsewhere with `compare` (DR-0039)."
        ),
    )
    run.add_argument(
        "--output",
        type=Path,
        default=Path("evals/runs/latest.json"),
        help="Local Promptfoo JSON output path (default: evals/runs/latest.json).",
    )

    compare = commands.add_parser(
        "compare",
        help="Compare two runs: Promptfoo exports, JSONL or Inspect AI logs (DR-0047).",
    )
    compare.add_argument("--baseline", required=True, type=Path)
    compare.add_argument("--candidate", required=True, type=Path)
    compare.add_argument(
        "--output",
        type=Path,
        default=Path("evals/runs/comparison.md"),
        help="Local Markdown report path (default: evals/runs/comparison.md).",
    )
    compare.add_argument("--confidence", type=float, default=0.95)
    compare.add_argument("--bootstrap-iterations", type=int, default=10_000)
    compare.add_argument("--seed", type=int, default=0)
    compare.add_argument(
        "--margin",
        type=float,
        default=None,
        help=(
            "Largest pass-rate decline that would not matter, as a fraction (0.05 = 5 "
            "points). Declare it before looking at results."
        ),
    )
    compare.add_argument(
        "--scorer", help="Inspect AI logs: the scorer to read when a log has several (DR-0047)."
    )
    compare.add_argument(
        "--repeated",
        action="store_true",
        help=(
            "The suite ran each case several times (promptfoo --repeat). Each case's runs "
            "become one pass rate, the interval is a paired t interval on per-case "
            "differences, and flaky cases are reported."
        ),
    )
    compare.add_argument(
        "--gate",
        action="store_true",
        help="Exit 1 unless the verdict is improved, equivalent or non-inferior, and stays so "
        "with the candidate's new errors counted as failures. Only `evalid gate` checks "
        "critical cases, critical checks and limits, and counts missing repeats.",
    )

    holdout = commands.add_parser(
        "holdout",
        help="A sealed holdout for agent tuning: split once, try on development cases, "
        "decide on held-out ones (DR-0052).",
    )
    holdout_commands = holdout.add_subparsers(dest="holdout_command", required=True)
    holdout_split = holdout_commands.add_parser(
        "split",
        help="Split a suite's cases once into development and held-out cases, and seal it.",
    )
    holdout_split.add_argument(
        "--run", required=True, type=Path, help="A run listing the suite's cases (any format)."
    )
    holdout_split.add_argument(
        "--fraction", type=float, default=0.3, help="Share of cases to hold out (default 0.3)."
    )
    holdout_split.add_argument("--seed", type=int, default=0, help="Seed for the random draw.")
    holdout_split.add_argument(
        "--max-verdicts",
        type=int,
        default=1,
        help="Holdout verdicts allowed; each is tested at 1 - alpha/m (default 1).",
    )
    holdout_split.add_argument(
        "--confidence",
        type=float,
        default=0.95,
        help="Family confidence for the verdicts, fixed now (default 0.95).",
    )
    holdout_split.add_argument(
        "--margin",
        type=float,
        default=None,
        help="Largest pass-rate decline that would not matter, fixed now for every verdict.",
    )
    holdout_split.add_argument(
        "--manifest", type=Path, default=Path("evals/holdout.json"), help="Manifest to create."
    )
    for name, purpose in (
        ("attempt", "Compare two runs on the development cases only, and log the attempt."),
        ("verdict", "Compare two runs on the held-out cases only, at an adjusted confidence."),
    ):
        use = holdout_commands.add_parser(name, help=purpose)
        use.add_argument(
            "--manifest", type=Path, default=Path("evals/holdout.json"), help="The manifest."
        )
        use.add_argument("--baseline", required=True, type=Path)
        if name == "verdict":
            use.add_argument(
                "--candidate",
                required=True,
                type=Path,
                action="append",
                help="Candidate run (repeatable; several share the verdict by Holm, DR-0053).",
            )
        else:
            use.add_argument("--candidate", required=True, type=Path)
        use.add_argument(
            "--output",
            type=Path,
            default=Path(f"evals/runs/holdout-{name}.md"),
            help=f"Report path (default: evals/runs/holdout-{name}.md).",
        )
        if name == "attempt":
            use.add_argument(
                "--confidence",
                type=float,
                default=None,
                help="Defaults to the confidence fixed at the split.",
            )
            use.add_argument(
                "--margin",
                type=float,
                default=None,
                help="Defaults to the margin fixed at the split.",
            )
        use.add_argument("--bootstrap-iterations", type=int, default=10_000)
        use.add_argument("--seed", type=int, default=0)
        use.add_argument("--scorer", help="Inspect AI logs: the scorer to read.")
        use.add_argument(
            "--repeated",
            action="store_true",
            help="Each case ran several times; the pass-rate interval is then a paired t "
            "interval on per-case differences (DR-0054).",
        )
        if name == "verdict":
            use.add_argument(
                "--gate",
                action="store_true",
                help="Exit 1 unless a candidate is improved, equivalent or non-inferior.",
            )

    classification = commands.add_parser(
        "classification",
        help="Evaluate a declared binary or multiclass classification task (DR-0032).",
    )
    classification_commands = classification.add_subparsers(
        dest="classification_command", required=True
    )
    classification_report = classification_commands.add_parser(
        "report", help="Measures for one run: confusion matrix, accuracy, kappa, MCC, per class."
    )
    classification_report.add_argument(
        "--run", required=True, type=Path, help="Promptfoo JSON export or JSONL (DR-0047)."
    )
    classification_compare = classification_commands.add_parser(
        "compare", help="Two runs on the same cases: paired accuracy and per-class differences."
    )
    classification_compare.add_argument("--baseline", required=True, type=Path)
    classification_compare.add_argument("--candidate", required=True, type=Path)
    classification_compare.add_argument("--bootstrap-iterations", type=int, default=10_000)
    classification_compare.add_argument("--seed", type=int, default=0)
    classification_compare.add_argument(
        "--margin",
        type=float,
        default=None,
        help=(
            "Largest accuracy decline that would not matter, as a fraction (0.05 = 5 points). "
            "Declare it before looking at results; allows a 'not worse' reading."
        ),
    )
    for sub, default in (
        (classification_report, "reports/classification.md"),
        (classification_compare, "reports/classification-comparison.md"),
    ):
        sub.add_argument(
            "--task",
            required=True,
            choices=("binary", "multiclass"),
            help="binary: two classes, one positive. multiclass: three or more, one per case.",
        )
        sub.add_argument(
            "--classes",
            required=True,
            help="Every permitted class, comma-separated. Never inferred from the data.",
        )
        sub.add_argument(
            "--positive", help="The positive class of a binary task: one of --classes."
        )
        sub.add_argument(
            "--reject-label",
            help="A prediction meaning the classifier abstained (hand-off, unsure); never a "
            "reference (DR-0033).",
        )
        sub.add_argument(
            "--unknown-label",
            help="A reference and prediction meaning none of the declared classes "
            "(out of scope) (DR-0033).",
        )
        sub.add_argument("--confidence", type=float, default=0.95)
        sub.add_argument(
            "--output", type=Path, default=Path(default), help="Local Markdown report path."
        )

    fairness = commands.add_parser(
        "fairness",
        help="Compare counterfactual variants of the same cases against a reference variant.",
    )
    fairness.add_argument("--run", required=True, type=Path, help="Promptfoo JSON export.")
    fairness.add_argument(
        "--reference", required=True, help="Variant every other variant is compared with."
    )
    fairness.add_argument(
        "--attribute", help="Attribute to analyse when the export varies several."
    )
    fairness.add_argument(
        "--margin",
        type=float,
        help="Largest pass-rate difference either way that would not matter (0.05 = 5 points).",
    )
    fairness.add_argument("--confidence", type=float, default=0.95)
    fairness.add_argument(
        "--output", type=Path, default=Path("reports/fairness.md"), help="Markdown report path."
    )

    disparity = commands.add_parser(
        "disparity",
        help="Compare pass rates across subgroups against a reference group.",
    )
    disparity.add_argument("--run", required=True, type=Path, help="Promptfoo JSON export.")
    disparity.add_argument(
        "--attribute", required=True, help="Metadata key holding each case's subgroup label."
    )
    disparity.add_argument(
        "--reference", required=True, help="Subgroup every other subgroup is compared with."
    )
    disparity.add_argument("--confidence", type=float, default=0.95)
    disparity.add_argument(
        "--output", type=Path, default=Path("reports/disparity.md"), help="Markdown report path."
    )

    threshold = commands.add_parser(
        "threshold",
        help="Propose a score threshold for each error-cost profile on a scored classifier.",
    )
    threshold.add_argument(
        "--run", required=True, type=Path, help="Promptfoo export with numeric scores."
    )
    threshold.add_argument(
        "--positive", required=True, help="Reference label of the positive class."
    )
    threshold.add_argument(
        "--profile",
        help="must-never-miss, must-never-falsely-flag, balanced or ranked-not-gated "
        "(or declare metadata.error_cost_profile in the suite).",
    )
    threshold.add_argument(
        "--holdout", type=Path, help="Separate export to test the proposed thresholds on."
    )
    threshold.add_argument("--confidence", type=float, default=0.95)
    threshold.add_argument(
        "--output", type=Path, default=Path("reports/thresholds.md"), help="Markdown report path."
    )

    agreement = commands.add_parser(
        "agreement", help="Agreement between raters on a ratings CSV (DR-0014)."
    )
    agreement.add_argument(
        "--ratings",
        required=True,
        type=Path,
        help="CSV with case_id, rater, rating and optional dimension, case_type, notes.",
    )
    agreement.add_argument(
        "--scale", required=True, choices=SCALES, help="Declared scale of every rating."
    )
    agreement.add_argument(
        "--adjudication", help="How disagreements are settled; echoed in the report."
    )
    agreement.add_argument(
        "--exclude-rater",
        action="append",
        default=[],
        help="Leave this rater out, e.g. the adjudicated reference or a judge (repeatable).",
    )
    agreement.add_argument("--confidence", type=float, default=0.95)
    agreement.add_argument("--seed", type=int, default=0, help="Bootstrap seed.")
    agreement.add_argument(
        "--output",
        type=Path,
        default=Path("reports/agreement.md"),
        help="Markdown report path.",
    )

    reliability = commands.add_parser(
        "reliability", help="Reliability of numeric scores across raters or judges (DR-0018)."
    )
    reliability.add_argument(
        "--ratings", required=True, type=Path, help="DR-0014 ratings CSV with numeric scores."
    )
    reliability.add_argument(
        "--raters",
        required=True,
        choices=("random", "fixed"),
        help="random: raters stand for a wider pool; fixed: these exact raters are always used.",
    )
    reliability.add_argument(
        "--agreement",
        required=True,
        choices=("absolute", "consistency"),
        help="absolute: scores are read against a threshold; consistency: only ordering matters.",
    )
    reliability.add_argument("--dimension", help="Dimension to analyse.")
    reliability.add_argument(
        "--exclude-rater",
        action="append",
        default=[],
        help="Leave this rater out, e.g. the adjudicated reference (repeatable).",
    )
    reliability.add_argument("--confidence", type=float, default=0.95)
    reliability.add_argument(
        "--output", type=Path, default=Path("reports/reliability.md"), help="Markdown report path."
    )

    preference = commands.add_parser(
        "preference", help="Rank systems from pairwise judgments (Bradley-Terry, DR-0020)."
    )
    preference.add_argument(
        "--comparisons", required=True, type=Path, help="Pairwise comparisons CSV (DR-0020)."
    )
    preference.add_argument(
        "--reference", required=True, help="System that strengths are measured against."
    )
    preference.add_argument("--confidence", type=float, default=0.95)
    preference.add_argument(
        "--output", type=Path, default=Path("reports/preference.md"), help="Report path."
    )

    g_study = commands.add_parser(
        "generalizability",
        help="Split score variance across cases, raters and runs (G theory, DR-0021).",
    )
    g_study.add_argument("--scores", required=True, type=Path, help="Scores CSV (DR-0021).")
    g_study.add_argument("--dimension", help="Rubric dimension, when there are several.")
    g_study.add_argument(
        "--exclude-rater", action="append", default=[], help="Leave this rater out (repeatable)."
    )
    g_study.add_argument(
        "--d-raters", type=_sizes, default=(), help="Raters to project, e.g. 1,2,3."
    )
    g_study.add_argument("--d-runs", type=_sizes, default=(), help="Runs to project, e.g. 1,3,5.")
    g_study.add_argument("--confidence", type=float, default=0.95)
    g_study.add_argument("--resamples", type=_positive, default=1000)
    g_study.add_argument("--seed", type=int, default=20261221)
    g_study.add_argument(
        "--output", type=Path, default=Path("reports/generalizability.md"), help="Report path."
    )

    items = commands.add_parser(
        "item-analysis",
        help="Check that items summed into one score hang together (alpha, DR-0022).",
    )
    items.add_argument("--scores", required=True, type=Path, help="Item scores CSV (DR-0022).")
    items.add_argument(
        "--exclude-item", action="append", default=[], help="Leave this item out (repeatable)."
    )
    items.add_argument("--confidence", type=float, default=0.95)
    items.add_argument(
        "--output", type=Path, default=Path("reports/item-analysis.md"), help="Report path."
    )

    validity = commands.add_parser(
        "validity",
        help="Review a validity evidence record: coverage and gaps, no verdict (DR-0023).",
    )
    validity.add_argument(
        "--record", required=True, type=Path, help="Validity evidence record (TOML, DR-0023)."
    )
    validity.add_argument(
        "--output", type=Path, default=Path("reports/validity.md"), help="Report path."
    )

    categorical = commands.add_parser(
        "categorical",
        help="Compare categorical outcomes across independent groups (DR-0028).",
    )
    categorical.add_argument(
        "--data", required=True, type=Path, help="Outcomes CSV: unit_id, group, outcome."
    )
    categorical.add_argument(
        "--group",
        action="append",
        default=[],
        help="A group in the pre-specified comparison (give at least two).",
    )
    categorical.add_argument("--confidence", type=float, default=0.95)
    categorical.add_argument(
        "--output", type=Path, default=Path("reports/categorical.md"), help="Report path."
    )

    means = commands.add_parser(
        "means",
        help="Compare a continuous outcome between two groups: paired or Welch t-test (DR-0029).",
    )
    means.add_argument(
        "--baseline", type=Path, help="Baseline run: Promptfoo export, JSONL or Inspect log."
    )
    means.add_argument(
        "--candidate", type=Path, help="Candidate run: Promptfoo export, JSONL or Inspect log."
    )
    means.add_argument(
        "--scorer", help="Inspect AI logs: the scorer to read when a log has several (DR-0047)."
    )
    means.add_argument(
        "--data", type=Path, help="Measurements CSV: unit_id, group, value (optional cluster)."
    )
    means.add_argument(
        "--group",
        action="append",
        default=[],
        help="With --data: a group to compare; give exactly two (difference = second - first).",
    )
    means.add_argument(
        "--design",
        choices=("paired", "independent"),
        help="With --data: paired (each unit measured in both groups) or independent.",
    )
    means.add_argument(
        "--metric",
        help="With exports: score, latency or cost (default score). With --data: the "
        "value's name in the report (default value).",
    )
    means.add_argument("--confidence", type=float, default=0.95)
    means.add_argument("--output", type=Path, default=Path("reports/means.md"), help="Report path.")

    anova = commands.add_parser(
        "anova",
        help="Compare a continuous outcome across three or more independent groups: Welch's "
        "ANOVA (DR-0030).",
    )
    anova.add_argument(
        "--data",
        required=True,
        type=Path,
        help="Measurements CSV: unit_id, group, value (optional cluster).",
    )
    anova.add_argument(
        "--group",
        action="append",
        default=[],
        help="A group to compare; give at least three.",
    )
    anova.add_argument("--metric", default="value", help="The value's name in the report.")
    anova.add_argument("--confidence", type=float, default=0.95)
    anova.add_argument("--output", type=Path, default=Path("reports/anova.md"), help="Report path.")

    repeatability = commands.add_parser(
        "repeatability",
        help="How much one configuration's outcomes vary across repeated runs (DR-0048).",
    )
    repeatability.add_argument(
        "--run",
        type=Path,
        help="A run with repeated cases: Promptfoo --repeat export, JSONL or Inspect log.",
    )
    repeatability.add_argument(
        "--data", type=Path, help="A CSV of case_id and value, one row per run."
    )
    repeatability.add_argument(
        "--scale",
        choices=("nominal", "numeric"),
        help="With --data: nominal (labels) or numeric values.",
    )
    repeatability.add_argument(
        "--metric",
        help="With --run: outcome (pass, fail or error; the default), score, latency or cost. "
        "With --data: the value's name in the report (default value).",
    )
    repeatability.add_argument(
        "--scorer", help="Inspect AI logs: the scorer to read when a log has several."
    )
    repeatability.add_argument(
        "--target-se",
        type=float,
        help="Numeric: plan the runs per case for a case mean's standard error of this size.",
    )
    repeatability.add_argument("--confidence", type=float, default=0.95)
    repeatability.add_argument(
        "--bootstrap-iterations",
        type=int,
        help="Pass/fail or nominal: resamples for the kappa interval (default 10000).",
    )
    repeatability.add_argument(
        "--seed", type=int, help="Pass/fail or nominal: the resampling seed (default 0)."
    )
    repeatability.add_argument(
        "--output", type=Path, default=Path("reports/repeatability.md"), help="Report path."
    )

    drift = commands.add_parser(
        "drift",
        help="Whether scheduled runs of a fixed suite have shifted or trended (DR-0049).",
    )
    drift.add_argument(
        "--data",
        type=Path,
        required=True,
        help="A CSV of run_at (ISO 8601 with a time zone) and value, one row per run; or the "
        "series --add-run keeps.",
    )
    drift.add_argument(
        "--baseline-runs",
        type=int,
        required=True,
        help="The first N runs form the baseline that sets the limits (at least 8).",
    )
    drift.add_argument(
        "--metric",
        help="The value's name in the report. With --add-run: pass_rate, score, latency or cost.",
    )
    drift.add_argument(
        "--alert-on",
        choices=("below", "above", "either"),
        help="Exit 1 when the latest run is beyond a limit on this side: below for a pass rate, "
        "above for latency (DR-0058).",
    )
    drift.add_argument(
        "--add-run",
        type=Path,
        nargs="+",
        metavar="RUN",
        help="Add these runs (Promptfoo, JSONL or Inspect) to the series first, one row each. "
        "Quote a name with a *: its files are repeats and make one row.",
    )
    drift.add_argument("--run-at", help="When the run ran, if its file doesn't say (ISO 8601).")
    drift.add_argument("--scorer", help="Inspect AI logs: the scorer to read.")
    drift.add_argument(
        "--ewma-lambda", type=float, default=0.2, help="EWMA smoothing constant, 0 to 1."
    )
    drift.add_argument("--ewma-width", type=float, default=3.0, help="EWMA limit width in sigmas.")
    drift.add_argument("--confidence", type=float, default=0.95)
    drift.add_argument("--output", type=Path, default=Path("reports/drift.md"), help="Report path.")

    consistency = commands.add_parser(
        "consistency",
        help="Whether one asset (prompt, skill, workflow) helps every model by the same amount "
        "(DR-0051).",
    )
    consistency_source = consistency.add_mutually_exclusive_group(required=True)
    consistency_source.add_argument(
        "--data", type=Path, help="Results CSV: case_id, the two factors, optional run, outcome."
    )
    consistency_source.add_argument(
        "--promptfoo",
        action="append",
        metavar="[LEVEL=]PATH",
        help="A Promptfoo export (models x prompts); repeat as LEVEL=PATH with --file-factor.",
    )
    consistency.add_argument("--file-factor", help="With several --promptfoo files: their factor.")
    consistency.add_argument(
        "--factor",
        action="append",
        required=True,
        help="Give two: the model factor (at least 3 levels), then the asset factor (2 levels).",
    )
    consistency.add_argument(
        "--reference",
        required=True,
        help="The asset factor's level without the asset; effects read with minus without.",
    )
    consistency.add_argument("--outcome", choices=("pass-fail", "number"), required=True)
    consistency.add_argument(
        "--metric",
        help="With --promptfoo and a number: score, latency or cost; with --data: a name.",
    )
    consistency.add_argument("--confidence", type=float, default=0.95)
    consistency.add_argument(
        "--output", type=Path, default=Path("reports/consistency.md"), help="Report path."
    )

    repeated = commands.add_parser(
        "repeated-measures",
        help="Compare the levels of one factor (models, versions, prompts) on the same cases: "
        "Cochran's Q or repeated-measures ANOVA, with Holm-adjusted pairs (DR-0035).",
    )
    repeated_source = repeated.add_mutually_exclusive_group(required=True)
    repeated_source.add_argument(
        "--data",
        type=Path,
        help="Results CSV: case_id, one column per factor, optional run, outcome (DR-0034).",
    )
    repeated_source.add_argument(
        "--promptfoo",
        action="append",
        metavar="[LEVEL=]PATH",
        help="A Promptfoo export; repeat as LEVEL=PATH to make each file a level of --file-factor.",
    )
    repeated.add_argument(
        "--file-factor", help="With several --promptfoo files: the factor their levels form."
    )
    repeated.add_argument(
        "--factor",
        action="append",
        required=True,
        help="The within-case factor compared (a column, or provider/prompt/--file-factor); "
        "give two for their interaction, the moderator first (DR-0036).",
    )
    repeated.add_argument("--outcome", choices=("pass-fail", "number"), required=True)
    repeated.add_argument(
        "--metric",
        help="With --promptfoo and a number: score, latency or cost. With --data: the "
        "outcome's name in the report.",
    )
    repeated.add_argument(
        "--reference",
        help="A level chosen before the results to compare every other level with; without "
        "it, every pair is compared. With two factors: the second factor's baseline level.",
    )
    repeated.add_argument("--confidence", type=float, default=0.95)
    repeated.add_argument(
        "--output", type=Path, default=Path("reports/repeated-measures.md"), help="Report path."
    )

    for sub in (means, repeated):
        sub.add_argument(
            "--better",
            choices=("higher", "lower"),
            help="Which direction of the outcome is better, for the plain-language reading. "
            "Pass rate and score default to higher, latency and cost to lower; a CSV value has "
            "no default (US-37).",
        )
        sub.add_argument(
            "--margin",
            type=float,
            help="The largest loss that would not matter, in the outcome's units (pass rate: "
            "a fraction such as 0.05), declared before the run; allows a 'not worse' reading.",
        )

    advise = commands.add_parser(
        "advise",
        help="Recommend an analysis from your question and design; asks for what is missing "
        "(DR-0031).",
    )
    for dimension in create_guidance_service().dimensions:
        if dimension.name == "groups":
            advise.add_argument(
                "--groups", type=int, help=f"{dimension.question} (a whole number, 2 or more)"
            )
            continue
        advise.add_argument(
            dimension.flag,
            choices=[c.value for c in dimension.choices],
            help=dimension.question,
        )

    calibration = commands.add_parser(
        "calibration",
        help="Score predicted probabilities and check their calibration (DR-0027).",
    )
    calibration.add_argument(
        "--run", required=True, type=Path, help="Promptfoo export with predicted probabilities."
    )
    calibration.add_argument(
        "--positive", required=True, help="Reference label the probability is for."
    )
    calibration.add_argument(
        "--scale",
        choices=("probability", "percent"),
        default="probability",
        help="Scale of the outputs: 0-1 (probability) or 0-100 (percent).",
    )
    calibration.add_argument("--bins", type=int, default=10, help="Equal-width bins (default 10).")
    calibration.add_argument("--confidence", type=float, default=0.95)
    calibration.add_argument(
        "--output", type=Path, default=Path("reports/calibration.md"), help="Report path."
    )

    invariance = commands.add_parser(
        "invariance",
        help="Test whether 0/1 items measure the same way in two groups (DR-0026).",
    )
    invariance.add_argument("--scores", required=True, type=Path, help="Item scores CSV.")
    invariance.add_argument("--groups", required=True, type=Path, help="Subject groups CSV.")
    invariance.add_argument("--reference", required=True, help="Reference group.")
    invariance.add_argument("--focal", required=True, help="Focal group.")
    invariance.add_argument(
        "--exclude-item", action="append", default=[], help="Leave this item out (repeatable)."
    )
    invariance.add_argument(
        "--output", type=Path, default=Path("reports/invariance.md"), help="Report path."
    )

    irt = commands.add_parser(
        "irt", help="Fit Rasch and 2PL item response models to 0/1 items (DR-0025)."
    )
    irt.add_argument("--scores", required=True, type=Path, help="Item scores CSV (DR-0022).")
    irt.add_argument(
        "--exclude-item", action="append", default=[], help="Leave this item out (repeatable)."
    )
    irt.add_argument("--output", type=Path, default=Path("reports/irt.md"), help="Report path.")

    dif = commands.add_parser(
        "dif",
        help="Find 0/1 items that behave differently for two groups (Mantel-Haenszel, DR-0024).",
    )
    dif.add_argument("--scores", required=True, type=Path, help="Item scores CSV (DR-0022).")
    dif.add_argument("--groups", required=True, type=Path, help="Subject groups CSV (DR-0024).")
    dif.add_argument("--reference", required=True, help="Reference group.")
    dif.add_argument("--focal", required=True, help="Focal group, compared with the reference.")
    dif.add_argument(
        "--exclude-item", action="append", default=[], help="Leave this item out (repeatable)."
    )
    dif.add_argument("--confidence", type=float, default=0.95)
    dif.add_argument("--output", type=Path, default=Path("reports/dif.md"), help="Report path.")

    bias = commands.add_parser("bias", help="Probe a judge for known biases (DR-0019).")
    probes = bias.add_subparsers(dest="probe", required=True)
    for name, help_text, needs_cases, needs_reference in (
        ("position", "Does the verdict change when the candidates swap order?", True, False),
        ("verbosity", "Does content-free padding raise the score?", True, False),
        ("self-preference", "Does the judge favour its own source's outputs?", True, True),
        ("central-tendency", "Does the judge compress or shift the scale?", False, True),
    ):
        probe = probes.add_parser(name, help=help_text)
        probe.add_argument("--ratings", required=True, type=Path, help="DR-0014 ratings CSV.")
        probe.add_argument("--judge", required=True, help="The judge's rater ID in the ratings.")
        if needs_cases:
            probe.add_argument(
                "--cases", required=True, type=Path, help="Case-facts CSV (DR-0019)."
            )
        if needs_reference:
            probe.add_argument(
                "--reference", required=True, help="The reference rater ID (human or adjudicated)."
            )
        probe.add_argument("--dimension", help="Dimension to analyse.")
        probe.add_argument("--confidence", type=float, default=0.95)
        probe.add_argument(
            "--output", type=Path, default=Path(f"reports/bias-{name}.md"), help="Report path."
        )
        if name == "verbosity":
            probe.add_argument("--original", required=True, help="Variant value of the original.")
            probe.add_argument("--padded", required=True, help="Variant value of the padded one.")
        if name == "self-preference":
            probe.add_argument("--own-source", required=True, help="The judge's own source.")
        if name == "central-tendency":
            probe.add_argument("--scale-min", type=float, help="Lowest point of the scale.")
            probe.add_argument("--scale-max", type=float, help="Highest point of the scale.")

    label = commands.add_parser(
        "label", help="Start the local labelling and double-review tool (DR-0017)."
    )
    label.add_argument("--cases", required=True, type=Path, help="CSV of case_id, content.")
    label.add_argument(
        "--ratings",
        required=True,
        type=Path,
        help="DR-0014 ratings CSV to read and update (created if missing).",
    )
    label.add_argument(
        "--labels", required=True, help="Allowed labels, comma-separated, e.g. fail,pass."
    )
    label.add_argument("--dimension", help="Dimension written on every row of this session.")
    label.add_argument(
        "--adjudicator", default="adjudicated", help="Rater ID for reference labels."
    )
    label.add_argument(
        "--hidden-rater",
        action="append",
        default=[],
        help="Rater whose rows stay in the file but are never shown (repeatable).",
    )
    label.add_argument("--seed", type=int, default=20261214, help="Case-order seed.")
    label.add_argument("--port", type=int, default=8765, help="Local port (127.0.0.1 only).")

    review = commands.add_parser(
        "review", help="Label two versions' outputs blind, then compare them (DR-0060)."
    )
    review_commands = review.add_subparsers(dest="review_command", required=True)
    prepare = review_commands.add_parser(
        "prepare", help="Mix both versions' outputs into one set to label, with a key."
    )
    for version in ("baseline", "candidate"):
        prepare.add_argument(
            f"--{version}",
            required=True,
            type=Path,
            help=f"CSV of case_id, content: the {version} version's outputs.",
        )
    prepare.add_argument(
        "--cases", required=True, type=Path, help="New file of items, for `label --cases`."
    )
    prepare.add_argument(
        "--key",
        required=True,
        type=Path,
        help="New file recording what each item is; keep it from raters.",
    )
    prepare.add_argument("--seed", type=int, default=20261214, help="Item-order seed.")
    runs = review_commands.add_parser(
        "runs", help="Turn the ratings into one pass/fail run per version, for `compare`."
    )
    runs.add_argument("--ratings", required=True, type=Path, help="The labels, as `label` saved.")
    runs.add_argument("--key", required=True, type=Path, help="The key `review prepare` wrote.")
    for version in ("baseline", "candidate"):
        runs.add_argument(
            f"--{version}",
            required=True,
            type=Path,
            help=f"New JSONL file to write for the {version} version.",
        )
    runs.add_argument(
        "--pass",
        dest="pass_labels",
        default="pass",
        help="Ratings that count as a pass, comma-separated (default: pass).",
    )
    runs.add_argument(
        "--fail",
        dest="fail_labels",
        default="fail",
        help="Ratings that count as a fail, comma-separated (default: fail).",
    )
    runs.add_argument(
        "--reference",
        default="adjudicated",
        help="Rater whose rating settles an item (the labeling tool's adjudicator).",
    )
    runs.add_argument(
        "--exclude-rater",
        action="append",
        default=[],
        help="Rater to ignore, such as a judge (repeatable).",
    )
    runs.add_argument("--dimension", help="Which dimension to use when the ratings have several.")

    corrected = commands.add_parser(
        "corrected-rate",
        help="Correct a judge-scored suite pass rate for the judge's errors (DR-0016).",
    )
    corrected.add_argument(
        "--suite", required=True, type=Path, help="Ratings CSV with the judge's suite verdicts."
    )
    _add_judge_arguments(corrected, order_check=False)
    corrected.add_argument(
        "--output",
        type=Path,
        default=Path("reports/corrected-rate.md"),
        help="Markdown report path.",
    )

    judge = commands.add_parser(
        "judge", help="Check a binary judge against a human reference (DR-0015)."
    )
    _add_judge_arguments(judge, order_check=True)
    judge.add_argument(
        "--output", type=Path, default=Path("reports/judge.md"), help="Markdown report path."
    )

    roc = commands.add_parser(
        "roc", help="ROC and precision-recall evidence for a scored classifier."
    )
    roc.add_argument(
        "--run", required=True, type=Path, help="Promptfoo export with numeric scores."
    )
    roc.add_argument("--positive", required=True, help="Reference label of the positive class.")
    roc.add_argument(
        "--threshold",
        type=float,
        action="append",
        default=[],
        help="Score threshold to show as an operating point (repeatable; default: quartiles).",
    )
    roc.add_argument("--confidence", type=float, default=0.95)
    roc.add_argument(
        "--output", type=Path, default=Path("reports/roc.md"), help="Markdown report path."
    )

    kinds = commands.add_parser("kinds", help="Evaluation kinds: list the catalog or check a run.")
    kind_commands = kinds.add_subparsers(dest="kinds_command", required=True)
    kind_commands.add_parser("list", help="Print the six evaluation kinds and what each records.")
    kind_check = kind_commands.add_parser(
        "check", help="Check that every case declares a known kind with what it needs."
    )
    kind_check.add_argument("--run", required=True, type=Path, help="Promptfoo JSON export.")

    gate = commands.add_parser(
        "gate",
        help="Decide ship or block from a consumer's committed eval-gate.toml.",
    )
    gate.add_argument("--config", type=Path, default=Path("eval-gate.toml"))

    baseline = commands.add_parser("baseline", help="Keep the baseline a gate compares against.")
    baseline_commands = baseline.add_subparsers(dest="baseline_command", required=True)
    accept = baseline_commands.add_parser(
        "accept",
        help="Make the gate's candidate run its new baseline, without prompts or outputs "
        "(DR-0056).",
    )
    accept.add_argument("--config", type=Path, default=Path("eval-gate.toml"))
    accept.add_argument(
        "--commit", help="The commit the run came from (default: the one checked out)."
    )
    accept.add_argument(
        "--reason", help="Why, when the gate wouldn't pass this candidate. Kept in the record."
    )

    plan = commands.add_parser("plan", help="Plan how many cases a study needs.")
    plans = plan.add_subparsers(dest="plan_kind", required=True)
    zero = plans.add_parser("zero-failure", help="Cases needed to bound a failure rate.")
    zero.add_argument("--max-rate", type=float, required=True)
    zero.add_argument("--confidence", type=float, default=0.95)
    precision = plans.add_parser("pass-rate", help="Cases needed to estimate a pass rate.")
    precision.add_argument("--expected", type=float, required=True)
    precision.add_argument("--half-width", type=float, required=True)
    precision.add_argument("--confidence", type=float, default=0.95)
    paired = plans.add_parser("paired", help="Cases needed to compare two versions.")
    paired.add_argument(
        "--discordant-rate",
        type=float,
        required=True,
        help="Expected share of cases whose outcome differs between versions.",
    )
    paired.add_argument("--difference", type=float, default=0.0)
    paired.add_argument("--margin", type=float, default=None)
    paired.add_argument("--power", type=float, default=0.80)
    paired.add_argument("--confidence", type=float, default=0.95)
    detectable = plans.add_parser(
        "detectable", help="Smallest improvement a suite of a given size can detect."
    )
    detectable.add_argument("--cases", type=int, required=True)
    detectable.add_argument("--discordant-rate", type=float, required=True)
    detectable.add_argument("--power", type=float, default=0.80)
    detectable.add_argument("--confidence", type=float, default=0.95)
    for planned in (zero, precision, paired, detectable):
        _add_plan_cost_options(planned, compares=planned in (paired, detectable))
    badge = commands.add_parser(
        "badge",
        help="Make a verdict badge from a saved --json result (DR-0046).",
        description=(
            "Make a badge for a pull request or README from a result saved with --json: "
            "`evalid | improved +23.3 pts [+12.1, +35.5] n=60 paired`. Needs a directional "
            "verdict (compare, gate, classification compare, or means or repeated-measures "
            "with --better)."
        ),
    )
    badge.add_argument("--result", type=Path, required=True, help="The --json file.")
    badge.add_argument(
        "--format", choices=("svg", "text"), default="svg", help="Badge format (default: svg)."
    )
    badge.add_argument("--output", type=Path, required=True, help="Where to write the badge.")
    comment = commands.add_parser(
        "comment",
        help="Write a pull-request comment from a saved --json result (DR-0046).",
        description=(
            "Write a Markdown comment for a pull request from a result saved with --json: the "
            "verdict, the estimate and the plain-language readings. Its first line is "
            "`<!-- evalid:comment -->`, so a workflow can find and update it."
        ),
    )
    comment.add_argument("--result", type=Path, required=True, help="The --json file.")
    comment.add_argument("--output", type=Path, required=True, help="Where to write the comment.")
    commands.add_parser(
        "mcp",
        help="Serve the commands as MCP tools over standard input and output (DR-0045).",
        description=(
            "Run a local MCP server over stdio for agents such as Claude Code. Each tool runs "
            "one command and returns its evalid.result.v2 JSON. Configure your MCP client to "
            "start `evalid mcp` in the folder your eval files are in."
        ),
    )
    _add_json_options(parser)
    return parser


def _run_local_suite(output: Path) -> int:
    project_root = Path.cwd()
    from evalid.adapters.promptfoo_json import PromptfooJsonReader
    from evalid.adapters.promptfoo_runner import PromptfooLocalRunner

    exported_path = PromptfooLocalRunner().run(output, project_root)
    run = PromptfooJsonReader().read(exported_path)
    evaluated = sum(case.status != "error" for case in run.cases)
    passes = sum(case.status == "pass" for case in run.cases)
    errors = sum(case.status == "error" for case in run.cases)
    _say(
        f"Saved {exported_path}. {passes}/{evaluated} evaluated cases passed; "
        f"{errors} provider/runtime errors.",
        sys.stdout,
    )
    return 0


def check_scorer(sources: tuple[Path, ...], scorer: str | None) -> None:
    """`--scorer` (or a gate's `scorer`) is refused unless a file is an Inspect AI log."""
    from evalid.adapters.run_formats import check_scorer as check

    check(sources, scorer)


def _compare_runs(args: argparse.Namespace) -> int:
    check_scorer((args.baseline, args.candidate), args.scorer)
    service = create_comparison_service(args.scorer)
    result = service.compare(
        args.baseline,
        args.candidate,
        confidence_level=args.confidence,
        bootstrap_iterations=args.bootstrap_iterations,
        seed=args.seed,
        margin=args.margin,
        repeated=args.repeated,
    )
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local report to {args.output}.", sys.stdout)
    _say(f"Verdict: {result.decision.verdict}. {result.decision.explanation}", sys.stdout)
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    if args.gate and not result.shown_safe:
        _say("Gate: blocked.", sys.stderr)
        return 1
    return 0


def _holdout(args: argparse.Namespace) -> int:
    from evalid.composition import create_holdout_service

    if args.holdout_command == "split":
        _check_confidence(args.confidence)
        split = create_holdout_service().split(
            args.run,
            args.fraction,
            args.seed,
            args.max_verdicts,
            args.confidence,
            args.margin,
            args.manifest,
        )
        _keep(args, split)
        manifest = split.manifest
        _say(
            f"Wrote {args.manifest}: {len(manifest.development)} development cases and "
            f"{len(manifest.holdout)} held-out cases; {manifest.max_verdicts} verdict(s) allowed.",
            sys.stdout,
        )
        for note in split.notes:
            _say(note, sys.stdout)
        return 0
    confidence = getattr(args, "confidence", None)
    if confidence is not None:
        _check_confidence(confidence)
    given = cast(list[Path] | Path, args.candidate)
    candidates = given if isinstance(given, list) else [given]
    check_scorer((cast(Path, args.baseline), *candidates), args.scorer)
    result = create_holdout_service(args.scorer).use(
        args.holdout_command,
        args.manifest,
        args.baseline,
        candidates,
        args.output,
        args.bootstrap_iterations,
        args.seed,
        args.repeated,
        confidence,
        getattr(args, "margin", None),
    )
    _keep(args, result)
    _say(f"Wrote local report to {args.output}.", sys.stdout)
    words = [c.comparison.decision.verdict for c in result.candidates]
    if result.phase == "attempt":
        _say(f"Attempt {result.number}, a reading and not a verdict: {words[0]}.", sys.stdout)
        return 0
    if len(words) == 1:
        decision = result.candidates[0].comparison.decision
        _say(
            f"Holdout verdict {result.number} of {result.allowed}: {decision.verdict}. "
            f"{decision.explanation}",
            sys.stdout,
        )
    else:
        shown = "; ".join(f"{c.name}: {c.comparison.decision.verdict}" for c in result.candidates)
        _say(f"Holdout verdict {result.number} of {result.allowed}: {shown}.", sys.stdout)
    if args.gate and not SHOWN_SAFE & set(words):
        _say("Gate: blocked.", sys.stderr)
        return 1
    return 0


def _classification(args: argparse.Namespace) -> int:
    design = ClassificationDesign(
        args.task,
        tuple(name.strip() for name in args.classes.split(",")),
        args.positive.strip() if args.positive is not None else None,
        args.reject_label.strip() if args.reject_label is not None else None,
        args.unknown_label.strip() if args.unknown_label is not None else None,
    )
    service = create_classification_comparison_service()
    if args.classification_command == "report":
        summary = service.summarize(args.run, design, args.confidence)
        service.write_summary(summary, args.output)
        _keep(args, summary)
        accuracy = summary.accuracy
        _say(
            f"Accuracy: {accuracy.count} of {accuracy.total} ({_share(accuracy.estimate)}); "
            f"kappa {_three(summary.kappa)}; MCC {_three(summary.mcc)}; "
            f"invalid predictions {summary.invalid_count}; run errors {summary.error_count}.",
            sys.stdout,
        )
    else:
        result = service.compare(
            args.baseline,
            args.candidate,
            design,
            confidence_level=args.confidence,
            bootstrap_iterations=args.bootstrap_iterations,
            seed=args.seed,
            margin=args.margin,
        )
        service.write_report(result, args.output)
        _keep(args, result)
        difference = result.accuracy_difference
        _say(
            f"Accuracy: baseline {_share(result.baseline.accuracy.estimate)}, candidate "
            f"{_share(result.candidate.accuracy.estimate)} on {result.paired_count} cases; "
            f"difference {difference.estimate:+.1%} [{difference.lower:+.1%}, "
            f"{difference.upper:+.1%}]; exact McNemar p = {result.accuracy_test.p_value:.4g}.",
            sys.stdout,
        )
        _say(f"Verdict: {result.decision.verdict}. {result.decision.explanation}", sys.stdout)
    _say(f"Report: {args.output}", sys.stdout)
    return 0


def _share(value: float | None) -> str:
    return f"{value:.1%}" if value is not None else "n/a"


def _three(value: float | None) -> str:
    return f"{value:.3f}" if value is not None else "n/a"


def _gate(args: argparse.Namespace) -> int:
    from evalid.adapters.gate_config import read_gate_config

    config = read_gate_config(args.config)
    if args.json not in (None, "-"):
        files = {"config": args.config, "baseline": config.baseline, "candidate": config.candidate}
        files |= {"report": config.report, "summary": config.summary}
        for variable in ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY"):
            if os.environ.get(variable):
                files[variable] = Path(os.environ[variable])
        for name, path in files.items():
            if _same_file(Path(args.json), path):
                args.json_unsafe = True
                raise ValueError(
                    f"--json {args.json} is the gate's {name} file; choose another path."
                )
    check_scorer((config.baseline, config.candidate), config.scorer)
    outcome = create_gate_service(config.scorer).run(config)
    _keep(args, outcome)
    decision = outcome.result.decision
    _say(f"Gate {config.name}: verdict {decision.verdict}. {decision.explanation}", sys.stdout)
    _say(f"Report: {config.report}", sys.stdout)
    if outcome.status != "passed":
        _say(f"Gate: {outcome.status}. {' '.join(outcome.reasons)}", sys.stderr)
    return 0 if outcome.passed else 1


def _baseline_accept(args: argparse.Namespace) -> int:
    from evalid.adapters.gate_config import read_gate_config
    from evalid.domain.baseline import record_path

    config = read_gate_config(args.config)
    if config.baseline.suffix.lower() != ".jsonl":
        raise ValueError(
            f"An accepted baseline is a .jsonl file without prompts or outputs, but `baseline` in "
            f"{args.config} is {config.baseline.name}. Point it at a .jsonl path."
        )
    if config.baseline_is_link or record_path(config.baseline).is_symlink():
        raise ValueError(
            f"The baseline in {args.config}, or its record, is a symbolic link; refusing to "
            "write through it."
        )
    for path in (config.baseline, record_path(config.baseline)):
        for other in (config.candidate, config.report, config.summary, args.config):
            if _same_file(path, other):
                raise ValueError(f"The baseline would replace {other}; choose another path.")
    for name in ("commit", "reason"):
        text = getattr(args, name)
        if text is not None and label_shaped(text) is None:
            raise ValueError(f"--{name} must be one line of 1 to {MAX_LABEL} printable characters.")
    check_scorer((config.candidate,), config.scorer)
    record = create_baseline_service(config.scorer).accept(config, args.commit, args.reason)
    _say(
        f"Accepted {config.candidate.name} as the baseline: {record.cases} cases, "
        f"{record.passed} of {record.runs} runs passed.",
        sys.stdout,
    )
    _say(f"Commit {config.baseline} and {record_path(config.baseline).name}.", sys.stdout)
    if record.errored:
        _say(
            f"Warning: {record.errored} runs with an error are in the baseline. The gate can't "
            "compare a case that only has errors; rerun them if you can.",
            sys.stderr,
        )
    if record.cached:
        noun = "response" if record.cached == 1 else "responses"
        _say(
            f"Warning: {record.cached} cached {noun} may come from an earlier model version.",
            sys.stderr,
        )
    return 0


def _check_output(args: argparse.Namespace) -> None:
    """A report never replaces one of its own inputs, under another name or a hard link, and
    never writes through a symlink (DR-0038)."""
    output = getattr(args, "output", None)
    if not isinstance(output, Path):
        return
    if output.is_symlink():
        raise ValueError(f"--output {output} is a symbolic link; refusing to write through it.")
    for name, candidate in _input_paths(args):
        if _same_file(output, candidate):
            raise ValueError(
                f"--output {output} is the same file as the input --{name.replace('_', '-')};"
                " choose another report path."
            )


def _json_target_problem(args: argparse.Namespace) -> str | None:
    """Like a report, the JSON never replaces an input or the report, and never writes
    through a symlink (DR-0038, DR-0044)."""
    if args.json == "-":
        return None
    target = Path(args.json)
    if target.is_symlink():
        return f"--json {target} is a symbolic link; refusing to write through it."
    if target.is_dir():
        return f"--json {target} is a folder; give a file path."
    output = getattr(args, "output", None)
    named = [*_input_paths(args), *([("output", output)] if isinstance(output, Path) else [])]
    for name, candidate in named:
        if _same_file(target, candidate):
            return (
                f"--json {target} is the same file as --{name.replace('_', '-')}; "
                "choose another path."
            )
    return None


def _input_paths(args: argparse.Namespace) -> list[tuple[str, Path]]:
    """Every path argument other than --output, including --promptfoo's [LEVEL=]PATH text."""
    found: list[tuple[str, Path]] = []
    for name, value in vars(args).items():
        if name == "output":
            continue
        values: list[object] = (
            cast(list[object], value) if isinstance(value, list) else [cast(object, value)]
        )
        for item in values:
            if isinstance(item, Path):
                found.append((name, item))
            elif name == "promptfoo" and isinstance(item, str):
                found.append((name, Path(item)))
                if "=" in item:
                    found.append((name, Path(item.split("=", 1)[1])))
    return found


def _same_file(first: Path, second: Path) -> bool:
    """Whether two paths name one file, or the first is a file the second's `*` matches."""
    if "*" in second.name:
        same_folder = _same_file(first.parent, second.parent)
        name, pattern = os.path.normcase(first.name), os.path.normcase(second.name)
        return (same_folder and fnmatchcase(name, pattern)) or any(
            _same_file(first, match) for match in second.parent.glob(second.name)
        )
    if first.exists() and second.exists():
        return os.path.samefile(first, second)
    return os.path.normcase(str(first.resolve())) == os.path.normcase(str(second.resolve()))


def _say(text: str, stream: TextIO) -> None:
    """Print text the stream can encode, so a legacy console encoding (cp1252) can't change
    the exit code. Characters it can't show are escaped; a UTF-8 terminal shows them as they
    are (audit S7)."""
    encoding = getattr(stream, "encoding", None) or "utf-8"
    try:
        text.encode(encoding)
    except LookupError:
        text = text.encode("ascii", "backslashreplace").decode("ascii")
    except UnicodeEncodeError:
        text = text.encode(encoding, "backslashreplace").decode(encoding)
    print(text, file=stream)


def _fairness(args: argparse.Namespace) -> int:
    service = create_counterfactual_service()
    result = service.analyze(
        args.run,
        args.reference,
        attribute=args.attribute,
        margin=args.margin,
        confidence_level=args.confidence,
    )
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local fairness report to {args.output}.", sys.stdout)
    for item in result.variants:
        _say(
            f"{item.variant}: {item.flip_rate.successes} of {item.pairs} pairs flipped; "
            f"Holm-adjusted p = {item.adjusted_p_value:.3g}.",
            sys.stdout,
        )
    return 0


def _disparity(args: argparse.Namespace) -> int:
    service = create_disparity_service()
    result = service.analyze(
        args.run, args.attribute, args.reference, confidence_level=args.confidence
    )
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local disparity report to {args.output}.", sys.stdout)
    for item in result.comparisons:
        _say(
            f"{item.name}: four-fifths screen {item.screen}; "
            f"Holm-adjusted p = {item.adjusted_p_value:.3g}.",
            sys.stdout,
        )
    return 0


def _threshold(args: argparse.Namespace) -> int:
    service = create_threshold_service()
    result = service.analyze(
        args.run,
        args.positive,
        profile=args.profile,
        holdout_source=args.holdout,
        confidence_level=args.confidence,
    )
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local threshold report to {args.output}.", sys.stdout)
    chosen = next(item for item in result.recommendations if item.profile == result.profile)
    _say(f"Declared profile {result.profile}: {chosen.rule}.", sys.stdout)
    return 0


def _roc(args: argparse.Namespace) -> int:
    service = create_roc_service()
    result = service.analyze(
        args.run,
        args.positive,
        thresholds=tuple(args.threshold),
        confidence_level=args.confidence,
    )
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local ROC report to {args.output}.", sys.stdout)
    _say(
        f"ROC AUC {result.auc.estimate:.3f}; average precision {result.average_precision:.3f} "
        f"(random ranking {result.random_average_precision:.3f}); {result.positives} positive, "
        f"{result.negatives} negative.",
        sys.stdout,
    )
    return 0


def _categorical(args: argparse.Namespace) -> int:
    setup = CategoricalSetup(tuple(name.strip() for name in args.group), args.confidence)
    service = create_categorical_service()
    result = service.analyze(args.data, setup)
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local categorical report to {args.output}.", sys.stdout)
    _say(
        f"{len(result.groups)} groups, {len(result.outcomes)} outcomes, {result.units} units "
        f"({result.left_out} in other groups left out).",
        sys.stdout,
    )
    if result.method == "chi-square":
        test = f"Pearson chi-square {result.statistic:.2f}, df {result.df}"
    else:
        test = (
            f"{result.method} (expected counts too sparse for chi-square: "
            f"{result.sparse_cells} of {result.cells_total} below 5)"
        )
    p = f"p {result.p_value:.3g}"
    if result.monte_carlo_se is not None:
        p += f" (Monte Carlo SE {result.monte_carlo_se:.2g})"
    _say(f"{test}, {p}", sys.stdout)
    _say(
        f"Cramer's V {result.cramers_v:.3f}, {result.v_level * 100:g}% interval "
        f"[{result.v_lower:.3f}, {result.v_upper:.3f}] "
        + (
            "(the upper end is the method's floor, not a confidence bound)"
            if result.v_upper_is_floor
            else "(each end a one-sided bound"
            + ("" if result.method == "chi-square" else "; approximate, from chi-square")
            + ")"
        ),
        sys.stdout,
    )
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    return 0


def _means(args: argparse.Namespace) -> int:
    check_margin(args.margin)
    exports = args.baseline is not None or args.candidate is not None
    if args.scorer is not None and not exports:
        raise ValueError("--scorer applies to Inspect AI logs given as --baseline and --candidate.")
    if exports and args.baseline is not None and args.candidate is not None:
        check_scorer((args.baseline, args.candidate), args.scorer)
    service = create_mean_comparison_service(args.scorer)
    if exports == (args.data is not None):
        raise ValueError(
            "Give either --baseline and --candidate (two runs) or --data (a measurements CSV)."
        )
    if exports:
        if args.baseline is None or args.candidate is None:
            raise ValueError("Give both --baseline and --candidate.")
        if args.group or args.design:
            raise ValueError("--group and --design apply to --data; exports are paired by case_id.")
        metric = args.metric or "score"
        if metric not in ("score", "latency", "cost"):
            raise ValueError(f"--metric for exports is score, latency or cost, not {metric!r}.")
        if args.better is not None and args.better != PROMPTFOO_BETTER[metric]:
            raise ValueError(
                f"For {metric}, {PROMPTFOO_BETTER[metric]} is better; --better cannot reverse it."
            )
        result = service.analyze_promptfoo(
            args.baseline, args.candidate, metric, args.confidence, args.margin
        )
    else:
        if len(args.group) != 2:
            raise ValueError("Give --group exactly twice: the difference is second - first.")
        if args.design is None:
            raise ValueError(
                "Declare --design paired (each unit measured in both groups) or --design "
                "independent (each unit in one group)."
            )
        setup = MeanSetup(
            (args.group[0].strip(), args.group[1].strip()),
            args.design,
            args.confidence,
            better=args.better,
            margin=args.margin,
        )
        result = service.analyze_file(args.data, args.metric or "value", setup)
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local mean comparison report to {args.output}.", sys.stdout)
    first, second = (g.name for g in result.groups)
    unit = "pairs" if result.setup.design == "paired" else "units"
    left_out = "; ".join(f"{reason}: {count}" for reason, count in result.left_out)
    _say(
        f"{result.metric}: {result.units} {unit} analysed; left out: {left_out or 'none'}.",
        sys.stdout,
    )
    _say(
        f"{result.method}: {second} - {first} = {result.difference:.4g} "
        f"[{result.lower:.4g}, {result.upper:.4g}], t {result.statistic:.3f}, "
        f"df {result.df:.4g}, p {result.p_value:.3g}",
        sys.stdout,
    )
    _say(
        f"Hedges' g {result.hedges_g:.3f} [{result.g_lower:.3f}, {result.g_upper:.3f}]",
        sys.stdout,
    )
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    return 0


def _anova(args: argparse.Namespace) -> int:
    service = create_anova_service()
    setup = AnovaSetup(tuple(name.strip() for name in args.group), args.confidence)
    result = service.analyze_file(args.data, args.metric, setup)
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local multi-group mean comparison report to {args.output}.", sys.stdout)
    left_out = "; ".join(f"{reason}: {count}" for reason, count in result.left_out)
    _say(
        f"{result.metric}: {result.units} units in {len(result.groups)} groups analysed; "
        f"left out: {left_out or 'none'}.",
        sys.stdout,
    )
    _say(
        f"Welch's ANOVA: F {result.statistic:.3f} on {result.df_between:g} and "
        f"{result.df_within:.4g} df, p {result.p_value:.3g}",
        sys.stdout,
    )
    _say(
        f"eta squared {result.eta_squared:.3f}, {result.eta_level * 100:g}% interval "
        f"[{result.eta_lower:.3f}, {result.eta_upper:.3f}]; "
        "this test does not say which groups differ.",
        sys.stdout,
    )
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    return 0


def _consistency(args: argparse.Namespace) -> int:
    _check_confidence(args.confidence)
    if args.confidence < 0.5:
        raise ValueError("consistency needs --confidence of at least 0.5.")
    factors = tuple(name.strip() for name in args.factor)
    if len(factors) != 2:
        raise ValueError(
            "consistency needs two factors: --factor MODEL --factor ASSET (the model first)."
        )
    service = create_consistency_service()
    if args.data is not None:
        if args.file_factor is not None:
            raise ValueError("--file-factor names the factor formed by --promptfoo files.")
        default = "pass rate" if args.outcome == "pass-fail" else "value"
        table = service.read_csv(args.data, factors, args.outcome, args.metric or default)
    else:
        metric = args.metric
        if metric is not None and metric not in ("score", "latency", "cost"):
            raise ValueError("With --promptfoo, --metric is score, latency or cost.")
        if args.outcome == "number" and metric is None:
            metric = "score"
        table = service.read_promptfoo(
            tuple(_level_and_path(item) for item in args.promptfoo),
            args.file_factor,
            factors,
            args.outcome,
            metric,
        )
    setup = ConsistencySetup(factors[0], factors[1], args.reference.strip(), args.confidence)
    result = service.analyze(table, setup)
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local consistency report to {args.output}.", sys.stdout)
    for effect in result.effects:
        _say(
            f"{effect.model}: {effect.difference:+.4g} [{effect.lower:+.4g}, "
            f"{effect.upper:+.4g}] over {effect.cases} cases",
            sys.stdout,
        )
    spread = result.heterogeneity
    _say(
        f"Do the effects differ between models? p {result.interaction.p_value:.3g}; "
        "between-model SD "
        f"{spread.tau2**0.5:.4g} [{spread.tau2_lower**0.5:.4g}, {spread.tau2_upper**0.5:.4g}]; "
        f"does the effect change sign? p {result.qualitative.p_value:.3g}.",
        sys.stdout,
    )
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    return 0


def _drift(args: argparse.Namespace) -> int:
    _check_confidence(args.confidence)
    # Within these bounds the 201-state Markov chain gives the run length accurately.
    if not 0.01 <= args.ewma_lambda <= 1:
        raise ValueError("--ewma-lambda must be between 0.01 and 1.")
    if not 0 < args.ewma_width <= 6:
        raise ValueError("--ewma-width must be more than 0 and at most 6 sigmas.")
    setup = DriftSetup(args.baseline_runs, args.ewma_lambda, args.ewma_width, args.confidence)
    check_baseline_runs(args.baseline_runs)
    service = create_drift_service(args.scorer)
    _add_drift_runs(args, service)
    result = service.analyze_file(
        args.data, args.metric, setup, args.alert_on, collecting=args.add_run is not None
    )
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local drift report to {args.output}.", sys.stdout)
    if isinstance(result, DriftPending):
        if result.status == "alert":
            return _drift_alert(result.message)
        _say(result.message, sys.stdout)
        return 0
    for run in result.runs:
        if not run.baseline and (run.xmr_beyond or run.ewma_beyond):
            charts = " and ".join(
                name for name, side in (("XmR", run.xmr_beyond), ("EWMA", run.ewma_beyond)) if side
            )
            _say(f"Signal: {run.run_at.isoformat()} beyond the {charts} limits.", sys.stdout)
    trend = result.trend
    p_text = "not available" if trend.p_value is None else f"{trend.p_value:.3g}"
    _say(
        f"Trend: Mann-Kendall p {p_text} (Hamed-Rao corrected); Sen's slope "
        f"{trend.sen_slope_per_day:+.4g} per day.",
        sys.stdout,
    )
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    if result.alert is not None:
        if result.alert.status == "alert":
            return _drift_alert(result.alert.reason)
        _say(f"No alert. {result.alert.reason}", sys.stdout)
    return 0


def _add_drift_runs(args: argparse.Namespace, service: "DriftService") -> None:
    """Record the runs `--add-run` names, after checking the options that go with it."""
    if args.add_run is None:
        if args.run_at is not None or args.scorer is not None:
            raise ValueError("--run-at and --scorer describe a run to add; give --add-run too.")
        return
    if args.metric not in SERIES_METRICS:
        raise ValueError(
            "--add-run needs --metric to say what to record: pass_rate, score, latency or cost."
        )
    if args.run_at is not None and len(args.add_run) > 1:
        raise ValueError("--run-at gives the time of one run; add these runs one at a time.")
    if args.data.is_symlink():
        raise ValueError(f"--data {args.data} is a symbolic link; refusing to write through it.")
    if any(_same_file(args.data, run) for run in args.add_run):
        raise ValueError("--data is one of the runs to add; choose another path for the series.")
    check_scorer(tuple(args.add_run), args.scorer)
    added = service.add_runs(args.data, args.add_run, args.metric, args.run_at)
    known = len(args.add_run) - added
    already = f" ({known} already there)" if known else ""
    _say(f"Added {added} to {args.data}{already}.", sys.stdout)


def _drift_alert(reason: str) -> int:
    """Say why on standard error, which GitHub's runner also reads, and give the exit code."""
    _say(f"Drift alert. {reason}", sys.stderr)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        from evalid.adapters.gate_outputs import annotation

        _say(annotation("error", "Evalid drift", reason), sys.stderr)
    return 1


def _check_confidence(level: float) -> None:
    if not 0 < level < 1:  # also refuses nan
        raise ValueError("--confidence must be a number between 0 and 1, such as 0.95.")


def _repeatability(args: argparse.Namespace) -> int:
    _check_confidence(args.confidence)
    if (args.run is None) == (args.data is None):
        raise ValueError("Give either --run (a run file) or --data (a CSV), not both.")
    if args.target_se is not None and not args.target_se > 0:
        raise ValueError("--target-se must be a positive number.")
    numeric = (
        args.scale == "numeric"
        if args.run is None
        else (args.metric or "outcome") in ("score", "latency", "cost")
    )
    for option, value in (
        ("--bootstrap-iterations", args.bootstrap_iterations),
        ("--seed", args.seed),
    ):
        if numeric and value is not None:
            raise ValueError(
                f"{option} applies to pass/fail or nominal outcomes, whose kappa interval is "
                "bootstrapped; numeric values use closed-form intervals. Leave it out."
            )
    iterations = 10_000 if args.bootstrap_iterations is None else args.bootstrap_iterations
    if iterations < 1:
        raise ValueError("--bootstrap-iterations must be at least 1.")
    setup = RepeatabilitySetup(
        args.confidence, args.target_se, iterations, 0 if args.seed is None else args.seed
    )
    service = create_repeatability_service()
    if args.run is not None:
        if args.scale is not None:
            raise ValueError("--scale applies to --data; a run file's scale follows --metric.")
        metric = args.metric or "outcome"
        if metric not in ("outcome", "score", "latency", "cost"):
            raise ValueError("--metric with --run must be outcome, score, latency or cost.")
        if metric == "outcome" and args.target_se is not None:
            raise ValueError("--target-se applies to a numeric metric (score, latency or cost).")
        check_scorer((args.run, args.run), args.scorer)
        result = service.analyze_run(args.run, metric, args.scorer, setup)
    else:
        if args.scale is None:
            raise ValueError("--data needs --scale nominal or --scale numeric; it isn't guessed.")
        if args.scorer is not None:
            raise ValueError("--scorer applies to Inspect AI logs given with --run.")
        if args.scale == "nominal" and args.target_se is not None:
            raise ValueError("--target-se applies to a numeric scale.")
        result = service.analyze_csv(args.data, args.scale, args.metric or "value", setup)
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local repeatability report to {args.output}.", sys.stdout)
    if result.nominal is not None:
        nominal = result.nominal
        kappa = "undefined" if nominal.kappa is None else f"{nominal.kappa:.3f}"
        _say(
            f"{nominal.all_agree.successes} of {nominal.cases} cases agree across all "
            f"{nominal.runs_per_case} runs; Fleiss' kappa {kappa}; "
            f"{len(nominal.unstable)} unstable.",
            sys.stdout,
        )
    if result.numeric is not None:
        numeric = result.numeric
        _say(
            f"Within-case SD {numeric.within_sd:.4g} [{numeric.within_sd_lower:.4g}, "
            f"{numeric.within_sd_upper:.4g}]; repeatability coefficient "
            f"{numeric.coefficient:.4g}.",
            sys.stdout,
        )
        if numeric.runs_needed is not None:
            _say(
                f"Runs per case for the target SE: {numeric.runs_needed} "
                f"({numeric.runs_needed_upper} at the SD's upper bound).",
                sys.stdout,
            )
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    return 0


def _repeated_measures(args: argparse.Namespace) -> int:
    service = create_repeated_measures_service()
    factors = tuple(name.strip() for name in args.factor)
    check_margin(args.margin)
    better = args.better
    if args.outcome == "pass-fail":
        if better == "lower":
            raise ValueError("For a pass rate, higher is better; --better cannot reverse it.")
        better = "higher"
    elif args.data is None:
        default = PROMPTFOO_BETTER.get(args.metric or "score")
        if better is not None and default is not None and better != default:
            raise ValueError(f"For {args.metric or 'score'}, {default} is better.")
        better = default
    setup = RepeatedSetup(
        factors,
        args.reference.strip() if args.reference is not None else None,
        args.confidence,
        better,
        args.margin,
    )
    if args.data is not None:
        if args.file_factor is not None:
            raise ValueError("--file-factor names the factor formed by --promptfoo files.")
        default = "pass rate" if args.outcome == "pass-fail" else "value"
        table = service.read_csv(args.data, factors, args.outcome, args.metric or default)
    else:
        metric = args.metric
        if metric is not None and metric not in ("score", "latency", "cost"):
            raise ValueError("With --promptfoo, --metric is score, latency or cost.")
        if args.outcome == "number" and metric is None:
            metric = "score"
        table = service.read_promptfoo(
            tuple(_level_and_path(item) for item in args.promptfoo),
            args.file_factor,
            factors,
            args.outcome,
            metric,
        )
    if len(factors) == 2:
        return _interaction(service, table, setup, args)
    if len(factors) > 2:
        raise ValueError("Give one --factor, or two for their interaction (DR-0036).")
    result = service.analyze(table, setup)
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local repeated-measures report to {args.output}.", sys.stdout)
    cells = result.cells
    left_out = "; ".join(f"{reason}: {count}" for reason, count in cells.left_out)
    _say(
        f"{result.metric}: {len(cells.cases)} complete cases under {len(result.conditions)} "
        f"levels of {setup.factors[0]}; left out: {left_out or 'none'}.",
        sys.stdout,
    )
    if result.cochran is not None:
        q = result.cochran
        _say(f"Cochran's Q {q.statistic:.3f} on {q.df} df, p {q.p_value:.3g}", sys.stdout)
    elif result.anova is not None:
        a = result.anova
        _say(
            f"RM ANOVA F {a.statistic:.3f} on {a.df_numerator:g} and {a.df_denominator:g} df, "
            f"Greenhouse-Geisser p {a.p_gg:.3g} (epsilon {a.gg_epsilon:.3f}); generalized "
            f"eta squared {a.generalized_eta_squared:.3f}",
            sys.stdout,
        )
        if result.friedman is not None:
            f = result.friedman
            _say(
                f"Friedman chi-squared {f.statistic:.3f} on {f.df} df, p {f.p_value:.3g}; "
                f"Kendall's W {f.kendall_w:.3f}",
                sys.stdout,
            )
    else:
        _say("No omnibus test: it is undefined for these data (see the report).", sys.stdout)
    alpha = 1 - setup.confidence_level
    for pair in result.pairwise:
        _say(
            f"{pair.second} - {pair.first}: {pair.difference:+.4g} "
            f"[{pair.lower:+.4g}, {pair.upper:+.4g}], Holm p {p_text(pair.adjusted_p)} "
            f"({detection(pair.adjusted_p, alpha)})",
            sys.stdout,
        )
    return 0


def _level_and_path(item: str) -> tuple[str | None, Path]:
    """LEVEL=PATH, or a bare PATH (which may itself contain "=")."""
    level, separator, path = item.partition("=")
    if not separator or Path(item).exists():
        return None, Path(item)
    return level.strip(), Path(path)


def _interaction(
    service: "RepeatedMeasuresService",
    table: ResultsTable,
    setup: RepeatedSetup,
    args: argparse.Namespace,
) -> int:
    output = args.output
    result = service.analyze_interaction(table, setup)
    service.write_interaction_report(result, output)
    _keep(args, result)
    first, second = setup.factors
    effect = result.effects[2]
    _say(f"Wrote local two-factor report to {output}.", sys.stdout)
    test = (
        f"interaction F {effect.statistic:.3f}, Greenhouse-Geisser p {effect.p_gg:.3g} "
        f"({'detected' if result.interaction_detected else 'not detected'})"
        if isinstance(effect, EffectTest)
        else "interaction not tested (no case-to-case variation)"
    )
    _say(
        f"{result.metric}: {len(result.cells.cases)} complete cases; {first} x {second} {test}",
        sys.stdout,
    )
    alpha = 1 - setup.confidence_level
    for item in result.simple_effects:
        _say(
            f"{second} effect on {item.level}: {item.difference:+.4g} "
            f"[{item.lower:+.4g}, {item.upper:+.4g}], Holm p {p_text(item.adjusted_p)} "
            f"({detection(item.adjusted_p, alpha)})",
            sys.stdout,
        )
    return 0


def _advise(args: argparse.Namespace) -> int:
    service = create_guidance_service()
    design: dict[str, str] = {}
    for dimension in service.dimensions:
        value = getattr(args, dimension.name.replace("-", "_"))
        if value is None:
            continue
        if dimension.name == "groups":
            if value < 2:
                raise ValueError("--groups is the number of groups compared: 2 or more.")
            value = "two" if value == 2 else "three-or-more"
        design[dimension.name] = value
    advice = service.advise(design)
    _keep(args, advice)
    from evalid.adapters.text_advice import render_advice

    _say(render_advice(advice, service.dimensions), sys.stdout)
    return 0


def _calibration(args: argparse.Namespace) -> int:
    service = create_calibration_service()
    result = service.analyze(args.run, args.positive, args.scale, args.bins, args.confidence)
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local calibration report to {args.output}.", sys.stdout)
    left_out = result.errors + result.unusable + result.out_of_scale
    _say(
        f"{result.cases} cases ({result.positives} {result.positive_label}); {left_out} left "
        "out (errors, not numbers or outside the scale).",
        sys.stdout,
    )
    loss = "infinite" if result.log_loss.lower is None else f"{result.log_loss.value:.4f}"
    _say(f"Brier {result.brier.value:.4f}; log loss {loss}.", sys.stdout)
    if result.cox is not None:
        _say(
            f"Calibration slope {result.cox.slope:.2f} [{result.cox.slope_lower:.2f}, "
            f"{result.cox.slope_upper:.2f}] (1 is ideal); in-the-large {result.cox.large:+.2f} "
            "(0 is ideal).",
            sys.stdout,
        )
    _say(f"ROC AUC {result.auc.estimate:.3f} (discrimination, reported separately).", sys.stdout)
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    return 0


def _agreement(args: argparse.Namespace) -> int:
    service = create_agreement_service()
    result = service.analyze(
        args.ratings,
        args.scale,
        confidence_level=args.confidence,
        adjudication=args.adjudication,
        seed=args.seed,
        exclude_raters=[name.strip() for name in args.exclude_rater],
    )
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local agreement report to {args.output}.", sys.stdout)
    for item in result.dimensions:
        parts = [f"raw agreement {item.raw_agreement.estimate:.1%}"]
        if item.kappa is not None:
            parts.append(f"Cohen's kappa {item.kappa.estimate:.3f}")
        parts.append(
            "Krippendorff's alpha undefined"
            if item.alpha is None
            else f"Krippendorff's alpha {item.alpha.estimate:.3f}"
        )
        name = "all ratings" if item.dimension is None else item.dimension
        _say(
            f"{name}: {'; '.join(parts)}; {item.pairable_cases} cases, "
            f"{len(item.disagreements)} to adjudicate.",
            sys.stdout,
        )
    for skipped in result.skipped:
        name = "all ratings" if skipped.dimension is None else skipped.dimension
        _say(
            f"{name}: not analysed; {skipped.pairable_cases} case(s) rated by two or more "
            "raters, at least two needed.",
            sys.stdout,
        )
    return 0


def _add_judge_arguments(parser: argparse.ArgumentParser, *, order_check: bool) -> None:
    parser.add_argument("--holdout", required=True, type=Path, help="Held-out ratings CSV.")
    parser.add_argument(
        "--calibration",
        type=Path,
        help="Ratings used to build or tune the judge; must share no case ID with the holdout.",
    )
    parser.add_argument("--judge", required=True, help="Rater ID of the judge.")
    parser.add_argument(
        "--reference", required=True, help="Rater ID of the human or adjudicated reference."
    )
    parser.add_argument("--positive", required=True, help="Reference label the judge should catch.")
    parser.add_argument(
        "--judge-threshold",
        type=float,
        help="For numeric judge scores: a score at or above this counts as positive.",
    )
    parser.add_argument("--judge-version", required=True, help="Judge model and settings.")
    parser.add_argument("--rubric", required=True, type=Path, help="Rubric file (hashed only).")
    parser.add_argument("--prompt", required=True, type=Path, help="Prompt file (hashed only).")
    if order_check:
        parser.add_argument(
            "--order-check", help="Rater ID of the judge's ratings with the order changed."
        )
    parser.add_argument("--dimension", help="Dimension to analyse when a file has several.")
    parser.add_argument("--confidence", type=float, default=0.95)


def _judge(args: argparse.Namespace) -> int:
    service = create_judge_calibration_service()
    result = service.analyze(
        args.holdout,
        judge=args.judge,
        reference=args.reference,
        positive_label=args.positive,
        judge_version=args.judge_version,
        rubric=args.rubric,
        prompt=args.prompt,
        calibration=args.calibration,
        judge_threshold=args.judge_threshold,
        order_rater=args.order_check,
        dimension=args.dimension,
        confidence_level=args.confidence,
    )
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local judge calibration report to {args.output}.", sys.stdout)
    held = result.holdout
    hit = "undefined" if held.hit_rate is None else f"{held.hit_rate.estimate:.1%}"
    alarm = (
        "undefined" if held.false_alarm_rate is None else f"{held.false_alarm_rate.estimate:.1%}"
    )
    _say(
        f"Held-out ({held.cases} cases): hit rate {hit}, false-alarm rate {alarm}; "
        f"{len(held.misses)} missed, {len(held.false_alarms)} false alarms.",
        sys.stdout,
    )
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    return 0


def _corrected_rate(args: argparse.Namespace) -> int:
    service = create_corrected_rate_service()
    result = service.analyze(
        args.suite,
        args.holdout,
        judge=args.judge,
        reference=args.reference,
        positive_label=args.positive,
        judge_version=args.judge_version,
        rubric=args.rubric,
        prompt=args.prompt,
        calibration=args.calibration,
        judge_threshold=args.judge_threshold,
        dimension=args.dimension,
        confidence_level=args.confidence,
    )
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local corrected pass-rate report to {args.output}.", sys.stdout)
    corrected = result.corrected_pass_rate
    bounds = (
        "no interval"
        if corrected.lower is None or corrected.upper is None
        else f"[{corrected.lower:.1%}, {corrected.upper:.1%}]"
    )
    _say(
        f"{result.suite_cases} suite cases: apparent pass rate "
        f"{result.apparent_pass_rate.estimate:.1%}; corrected pass rate "
        f"{corrected.estimate:.1%} {bounds}.",
        sys.stdout,
    )
    if corrected.note:
        _say(f"Note: {corrected.note}", sys.stdout)
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    return 0


def _label(args: argparse.Namespace) -> int:
    labels = tuple(item.strip() for item in args.labels.split(",") if item.strip())
    if len(set(labels)) != len(labels):
        raise ValueError("A label appears more than once in --labels.")
    setup = LabellingSetup(
        labels=labels,
        dimension=None if args.dimension is None else args.dimension.strip(),
        adjudicator=args.adjudicator.strip(),
        hidden_raters=frozenset(name.strip() for name in args.hidden_rater),
        seed=args.seed,
    )
    app = create_labelling_app(args.cases, args.ratings, setup, args.port)
    _say(
        f"Labelling {args.cases.name} into {args.ratings}. Open http://127.0.0.1:{args.port}/ "
        "in a browser on this machine; press Ctrl+C to stop.",
        sys.stdout,
    )
    serve_labelling(app, args.port)
    return 0


def _review(args: argparse.Namespace) -> int:
    service = create_review_service()
    if args.review_command == "prepare":
        count = service.prepare(args.baseline, args.candidate, args.cases, args.key, seed=args.seed)
        _say(
            f"Wrote {count} items to {args.cases} and the key to {args.key}. Keep the key from "
            f"raters, then run: evalid label --cases {args.cases} --ratings LABELS.csv "
            "--labels pass,fail",
            sys.stdout,
        )
        return 0
    inputs = (args.ratings, args.key)
    for version, target in (("baseline", args.baseline), ("candidate", args.candidate)):
        if target.is_symlink():
            raise ValueError(f"--{version} {target} is a symbolic link; refusing to write to it.")
        if any(_same_file(target, source) for source in inputs):
            raise ValueError(f"--{version} {target} is an input file; choose another path.")
    if args.baseline.resolve() == args.candidate.resolve():
        raise ValueError("--baseline and --candidate must be different files.")
    rules = VerdictRules(
        pass_labels=_names(args.pass_labels),
        fail_labels=_names(args.fail_labels),
        reference=args.reference.strip(),
        excluded_raters=frozenset(name.strip() for name in args.exclude_rater),
        dimension=None if args.dimension is None else args.dimension.strip(),
    )
    verdicts = service.runs(args.ratings, args.key, args.baseline, args.candidate, rules)
    for version, target, outcomes in (
        ("baseline", args.baseline, verdicts.baseline),
        ("candidate", args.candidate, verdicts.candidate),
    ):
        passes = sum(outcome == "pass" for outcome in outcomes.values())
        _say(f"{version}: {passes} of {len(outcomes)} passed; wrote {target}.", sys.stdout)
    _say(
        f"{verdicts.items} items: {verdicts.by_reference} settled by {rules.reference!r}, "
        f"{verdicts.by_one_person} rated by one person. The interval `compare` gives reflects "
        "which cases you tested, not how other raters might have judged them.",
        sys.stdout,
    )
    _say(
        f"Next: evalid compare --baseline {args.baseline} --candidate {args.candidate}", sys.stdout
    )
    return 0


def _names(text: str) -> frozenset[str]:
    return frozenset(item.strip() for item in text.split(",") if item.strip())


def _reliability(args: argparse.Namespace) -> int:
    service = create_reliability_service()
    setup = ReliabilitySetup(
        raters=args.raters,
        agreement=args.agreement,
        dimension=None if args.dimension is None else args.dimension.strip(),
        excluded_raters=tuple(sorted({name.strip() for name in args.exclude_rater})),
    )
    result = service.analyze(args.ratings, setup, confidence_level=args.confidence)
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local reliability report to {args.output}.", sys.stdout)
    for label, estimate, sem in (
        ("one rater", result.single, result.sem_single),
        (f"mean of {len(result.raters)} raters", result.average, result.sem_average),
    ):
        value = "not estimable" if estimate.estimate is None else f"{estimate.estimate:.3f}"
        bounds = (
            "no interval"
            if estimate.lower is None or estimate.upper is None
            else f"[{estimate.lower:.3f}, {estimate.upper:.3f}]"
        )
        _say(f"{label}: {estimate.name} {value} {bounds}, SEM {sem:.3f}", sys.stdout)
    _say(f"{result.complete_cases} complete cases, {result.dropped_cases} dropped.", sys.stdout)
    for note in result.notes:
        _say(f"Note: {note}", sys.stdout)
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    return 0


def _preference(args: argparse.Namespace) -> int:
    service = create_preference_service()
    result = service.analyze(args.comparisons, args.reference.strip(), args.confidence)
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local preference report to {args.output}.", sys.stdout)
    for system in result.systems:
        if system.system == result.reference:
            _say(f"{system.system}: 0 (reference)", sys.stdout)
        else:
            _say(
                f"{system.system}: {system.strength:+.3f} "
                f"[{system.lower:+.3f}, {system.upper:+.3f}]",
                sys.stdout,
            )
    if result.fit_p_value is not None and result.fit_p_value < 1 - args.confidence:
        _say(
            f"Poor fit to one ranking (p = {result.fit_p_value:.4g}); see the report.",
            sys.stdout,
        )
    if result.best is not None:
        _say(f"Preferred to every other system: {result.best}.", sys.stdout)
    else:
        _say(
            "No single best system at this sample size; not significantly beaten: "
            + ", ".join(result.unbeaten)
            + ".",
            sys.stdout,
        )
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    return 0


def _sizes(text: str) -> tuple[int, ...]:
    try:
        sizes = tuple(int(part) for part in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"{text!r} is not a comma-separated list of whole numbers."
        ) from None
    if any(size < 1 for size in sizes):
        raise argparse.ArgumentTypeError("Every size must be at least 1.")
    return sizes


def _positive(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a whole number.") from None
    if value < 1:
        raise argparse.ArgumentTypeError("Must be at least 1.")
    return value


def _generalizability(args: argparse.Namespace) -> int:
    setup = GSetup(
        dimension=_stripped(args.dimension),
        excluded_raters=tuple(name.strip() for name in args.exclude_rater),
        d_raters=args.d_raters,
        d_runs=args.d_runs,
        resamples=args.resamples,
        seed=args.seed,
    )
    service = create_generalizability_service()
    result = service.analyze(args.scores, setup, args.confidence)
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local generalizability report to {args.output}.", sys.stdout)
    _say(
        f"{result.design}: {result.complete_cases} complete cases, "
        f"{len(result.raters)} raters, "
        + (f"{len(result.runs)} runs." if result.runs else "one run (no run column)."),
        sys.stdout,
    )
    for row in result.d_study:
        if row.observed:
            _say(
                f"Eρ² {row.generalizability:.3f} "
                f"[{row.generalizability_lower:.3f}, {row.generalizability_upper:.3f}], "
                f"Φ {row.dependability:.3f} "
                f"[{row.dependability_lower:.3f}, {row.dependability_upper:.3f}] "
                "as scored.",
                sys.stdout,
            )
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    return 0


def _item_analysis(args: argparse.Namespace) -> int:
    setup = ItemSetup(excluded_items=tuple(name.strip() for name in args.exclude_item))
    service = create_item_analysis_service()
    result = service.analyze(args.scores, setup, args.confidence)
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local item analysis report to {args.output}.", sys.stdout)
    _say(
        f"Cronbach's alpha {result.alpha:.3f} "
        f"[{result.alpha_lower:.3f}, {result.alpha_upper:.3f}] over "
        f"{len(result.items)} items and {result.subjects} complete subjects.",
        sys.stdout,
    )
    for item in result.items:
        if item.flags:
            _say(f"{item.item}: {', '.join(item.flags)}", sys.stdout)
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    return 0


def _validity(args: argparse.Namespace) -> int:
    service = create_validity_service()
    review = service.review(args.record, datetime.now(UTC).date())
    service.write_report(review, args.output)
    _keep(args, review)
    _say(f"Wrote local validity record report to {args.output}.", sys.stdout)
    for item in review.coverage:
        extra = [
            f"{count} {what}"
            for count, what in ((item.planned, "planned"), (item.missing, "missing"))
            if count and item.state not in ("planned", "known gap")
        ]
        _say(
            f"{item.source}: {item.state}" + (f" (+{', '.join(extra)})" if extra else ""),
            sys.stdout,
        )
    for warning in review.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    return 0


def _invariance(args: argparse.Namespace) -> int:
    setup = DifSetup(
        reference=args.reference.strip(),
        focal=args.focal.strip(),
        excluded_items=tuple(name.strip() for name in args.exclude_item),
    )
    service = create_invariance_service()
    result = service.analyze(args.scores, args.groups, setup)
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local invariance report to {args.output}.", sys.stdout)
    _say(
        f"{len(result.items)} items; {result.reference_subjects} {setup.reference} and "
        f"{result.focal_subjects} {setup.focal} subjects.",
        sys.stdout,
    )
    for test, label in ((result.metric_test, "Metric"), (result.scalar_test, "Scalar")):
        verdict = "rejected" if test.p_value < 0.05 else "not rejected"
        _say(
            f"{label} invariance: {verdict} (chi2 {test.chi2:.2f} on {test.df} df, "
            f"p {test.p_value:.3g})",
            sys.stdout,
        )
    for item in result.items:
        if item.p_holm < 0.05:
            _say(
                f"{item.item}: gap in P(1) {item.signed_difference:+.3f}, absolute "
                f"{item.unsigned_difference:.3f}, Holm p {item.p_holm:.3g}",
                sys.stdout,
            )
    if result.comparable and result.focal_mean is not None:
        _say(
            f"{setup.focal} mean ability {result.focal_mean:+.2f} reference SDs "
            "(comparison supported by these tests, not proven).",
            sys.stdout,
        )
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    return 0


def _irt(args: argparse.Namespace) -> int:
    setup = IrtSetup(excluded_items=tuple(name.strip() for name in args.exclude_item))
    service = create_irt_service()
    result = service.analyze(args.scores, setup)
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local IRT report to {args.output}.", sys.stdout)
    _say(f"{len(result.rasch.items)} items, {result.subjects} subjects.", sys.stdout)
    if result.lrt_trustworthy:
        _say(
            f"2PL vs Rasch: chi2 {result.lrt_chi2:.2f} on {result.lrt_df} df, p {result.lrt_p:.3g}",
            sys.stdout,
        )
    else:
        _say("2PL vs Rasch: not reported (see the warnings).", sys.stdout)
    for item in result.two_pl.items:
        if item.flags:
            _say(f"{item.item}: {'; '.join(item.flags)}", sys.stdout)
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    return 0


def _dif(args: argparse.Namespace) -> int:
    setup = DifSetup(
        reference=args.reference.strip(),
        focal=args.focal.strip(),
        excluded_items=tuple(name.strip() for name in args.exclude_item),
    )
    service = create_dif_service()
    result = service.analyze(args.scores, args.groups, setup, args.confidence)
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local DIF report to {args.output}.", sys.stdout)
    _say(
        f"{len(result.items)} items; {result.reference_subjects} {setup.reference} and "
        f"{result.focal_subjects} {setup.focal} complete subjects.",
        sys.stdout,
    )
    for item in result.items:
        if item.category is None and item.p_value < 0.05:
            if item.favours == "reference":
                direction = f"harder for {setup.focal}"
            elif item.favours == "focal":
                direction = f"easier for {setup.focal}"
            else:
                direction = "direction unclear"
            _say(
                f"{item.item}: not estimable ({direction}; one group never or always passes at "
                f"matched totals), Holm p {item.p_holm:.3g}",
                sys.stdout,
            )
        if item.category in ("B", "C"):
            _say(
                f"{item.item}: ETS {item.category}, delta {item.delta:+.2f}, "
                f"Holm p {item.p_holm:.3g}",
                sys.stdout,
            )
    if not any(
        item.category in ("B", "C") or (item.category is None and item.p_value < 0.05)
        for item in result.items
    ):
        _say("No item shows moderate or large DIF (ETS B or C).", sys.stdout)
    _say("DIF flags an item for a closer look; it is not proof of bias.", sys.stdout)
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    return 0


def _bias(args: argparse.Namespace) -> int:
    setup = ProbeSetup(
        probe=args.probe,
        judge=args.judge.strip(),
        dimension=None if args.dimension is None else args.dimension.strip(),
        reference=_stripped(getattr(args, "reference", None)),
        original=_stripped(getattr(args, "original", None)),
        padded=_stripped(getattr(args, "padded", None)),
        own_source=_stripped(getattr(args, "own_source", None)),
        scale_min=getattr(args, "scale_min", None),
        scale_max=getattr(args, "scale_max", None),
    )
    service = create_bias_probe_service()
    result = service.analyze(
        args.ratings, getattr(args, "cases", None), setup, confidence_level=args.confidence
    )
    service.write_report(result, args.output)
    _keep(args, result)
    _say(f"Wrote local {args.probe} probe report to {args.output}.", sys.stdout)
    if isinstance(result, PositionResult):
        _say(
            f"{result.consistent} of {result.pairs} pairs consistent across orders; "
            f"{result.favours_first} followed the first slot, {result.favours_second} the "
            "second.",
            sys.stdout,
        )
    elif isinstance(result, VerbosityResult):
        _say(
            f"padded higher on {result.higher}, same on {result.same}, lower on "
            f"{result.lower} of {result.pairs} items; shift {_shift(result.shift)}",
            sys.stdout,
        )
    elif isinstance(result, CentralTendencyResult):
        _say(
            f"SD ratio {result.spread.estimate:.3f} [{result.spread.lower:.3f}, "
            f"{result.spread.upper:.3f}]; mean shift {_shift(result.shift)}",
            sys.stdout,
        )
    else:
        _say(f"self-preference {_shift(result.gap)}", sys.stdout)
    for warning in result.warnings:
        _say(f"Warning: {warning}", sys.stdout)
    return 0


def _stripped(value: str | None) -> str | None:
    return None if value is None else value.strip()


def _shift(difference: MeanDifference) -> str:
    if difference.lower is None or difference.upper is None:
        return f"{difference.estimate:+.3f} (no interval)"
    return f"{difference.estimate:+.3f} [{difference.lower:+.3f}, {difference.upper:+.3f}]"


def _kinds(args: argparse.Namespace) -> int:
    if args.kinds_command == "list":
        for spec in EVAL_KIND_CATALOG:
            required = (*spec.required_text, *spec.required_number)
            _say(
                "\n".join(
                    [
                        f"## {spec.kind}",
                        f"Claim: {spec.claim}",
                        f"Reference evidence: {spec.reference_evidence}",
                        f"Unit: {spec.unit}",
                        f"Aggregation: {spec.aggregation}",
                        f"Assumptions: {spec.assumptions}",
                        f"Analysis: {spec.analysis}",
                        "Required metadata: "
                        + (", ".join(f"metadata.{name}" for name in required) or "none"),
                        "",
                    ]
                ),
                sys.stdout,
            )
        _keep(args, EVAL_KIND_CATALOG)
        return 0
    result = create_kind_check_service().check(args.run)
    _keep(args, result)
    if result.problems:
        for problem in result.problems:
            _say(f"evalid: {problem}", sys.stderr)
        _say(f"evalid: {len(result.problems)} declaration problem(s).", sys.stderr)
        return 2
    analyses = {spec.kind: spec.analysis for spec in EVAL_KIND_CATALOG}
    for kind, count in result.counts:
        noun = "case" if count == 1 else "cases"
        _say(f"{kind}: {count} {noun}. Analysis: {analyses[kind]}", sys.stdout)
    if result.mixed:
        _say(
            "This run mixes evaluation kinds; analyze each kind separately rather than "
            "pooling them into one pass rate.",
            sys.stdout,
        )
    return 0


def _add_plan_cost_options(plan: argparse.ArgumentParser, *, compares: bool) -> None:
    """Options that turn planned cases into calls and cost (US-78, DR-0061)."""
    cost = plan.add_argument_group("calls and cost")
    cost.add_argument("--repeats", type=int, help="Runs of each case (default: 1).")
    if compares:
        cost.add_argument(
            "--saved-baseline",
            action="store_true",
            help="Only the new version is run (default: both versions are counted).",
        )
    cost.add_argument(
        "--judge-calls", type=int, help="AI judge calls for each output (default: 0)."
    )
    cost.add_argument(
        "--price-per-call", type=float, help="Average price of one model call; 0 if local."
    )
    cost.add_argument(
        "--judge-price-per-call", type=float, help="Average price of one judge call; 0 if local."
    )
    cost.add_argument(
        "--budget",
        type=float,
        help="The most to spend, in the prices' currency. Shows what that many cases can do.",
    )
    cost.add_argument(
        "--max-calls",
        type=int,
        help="The most calls to make, judge included. Shows what that many cases can do.",
    )


def _call_plan(args: argparse.Namespace) -> CallPlan | None:
    """The calls each case takes, or None when no cost option was given."""
    saved = getattr(args, "saved_baseline", None)
    options = (
        args.repeats,
        args.judge_calls,
        args.price_per_call,
        args.judge_price_per_call,
        args.budget,
        args.max_calls,
    )
    if not saved and all(option is None for option in options):
        return None
    return CallPlan(
        repeats=1 if args.repeats is None else args.repeats,
        versions=2 if saved is False else 1,
        judge_calls=args.judge_calls or 0,
        price_per_call=args.price_per_call,
        judge_price_per_call=args.judge_price_per_call,
        budget=args.budget,
        max_calls=args.max_calls,
    )


def _affordable_reach(args: argparse.Namespace, cases: int) -> tuple[float | None, str]:
    """What a plan of this kind can do with `cases` cases: the number and the sentence."""
    if args.plan_kind == "zero-failure":
        bound = failure_rate_upper_bound(0, cases, args.confidence).upper
        return bound, f"zero failures would bound the failure rate at {bound:.1%}"
    if args.plan_kind == "pass-rate":
        interval = wilson_interval(round(args.expected * cases), cases, args.confidence)
        half_width = (interval.upper - interval.lower) / 2
        return half_width, f"the interval would be about +/-{half_width * 100:.1f} points"
    if _too_few_to_repeat(args, cases):
        return None, _REPEATS_NEED_CASES
    if args.plan_kind == "paired" and args.margin is not None:
        margin = smallest_checkable_margin(
            cases, args.discordant_rate, args.difference, args.power, args.confidence
        )
        if margin is None:
            return None, "no margin can be checked reliably"
        return margin, (
            f"the smallest margin you can check at {args.power:.0%} power is about "
            f"{margin * 100:.1f} points"
        )
    difference = detectable_paired_difference(
        cases, args.discordant_rate, args.power, args.confidence
    )
    if difference is None:
        return None, f"no difference is reliably detectable at {args.power:.0%} power"
    return difference, (
        f"improvements of about {difference * 100:.1f} points or more are detectable at "
        f"{args.power:.0%} power"
    )


_REPEATS_NEED_CASES = (
    f"no verdict is possible: a comparison of repeated runs needs at least "
    f"{MINIMUM_REPEATED_CASES} cases"
)


def _too_few_to_repeat(args: argparse.Namespace, cases: int) -> bool:
    """Whether `compare --repeated` would refuse a verdict on this many cases."""
    compares = args.plan_kind in ("paired", "detectable")
    return compares and (args.repeats or 1) > 1 and cases < MINIMUM_REPEATED_CASES


_PLAN_MEASURES = {
    "zero-failure": "failure_rate_bound",
    "pass-rate": "interval_half_width",
    "detectable": "detectable_difference",
}


def _plan_cost(args: argparse.Namespace, cases: int, calls: CallPlan) -> tuple[PlanCost, list[str]]:
    """The cost of `cases` cases and the lines that explain it."""
    outputs = cases * calls.outputs_per_case
    judge = outputs * calls.judge_calls
    try:
        total = None if calls.cost_per_case is None else float(calls.cost_per_case * cases)
    except OverflowError:
        raise ValueError("The total cost is too large to show. Check the prices.") from None
    lines = [
        f"Calls: {outputs + judge:,} ({cases:,} cases x {calls.repeats} "
        f"run{'s' if calls.repeats > 1 else ''} x {calls.versions} "
        f"version{'s' if calls.versions > 1 else ''}"
        + (f" = {outputs:,} model calls, plus {judge:,} judge calls" if judge else "")
        + "). Retries aren't counted."
    ]
    if total is not None:
        lines.append(f"Cost: about {_amount(total)}, in the currency of your prices.")
    if calls.repeats > 1:
        lines.append(
            "The case count is for one run per case. Repeats don't count as extra cases; for "
            "the same calls, more cases usually tell you more."
        )
    if _too_few_to_repeat(args, cases):
        lines.append(f"With {cases} cases, {_REPEATS_NEED_CASES}.")
    affordable = calls.affordable_cases
    covers = None if affordable is None else affordable >= cases
    value: float | None = None
    if covers:
        lines.append("Your limit covers this plan.")
    elif affordable == 0:
        lines.append("Your limit doesn't cover one case.")
    elif affordable is not None:
        value, reach = _affordable_reach(args, affordable)
        noun = "case" if affordable == 1 else "cases"
        lines.append(f"Your limit covers {affordable:,} {noun}. With that many, {reach}.")
    measure = _PLAN_MEASURES.get(args.plan_kind) or (
        "detectable_difference" if args.margin is None else "checkable_margin"
    )
    return (
        PlanCost(
            model_calls=outputs,
            judge_calls=judge,
            total_calls=outputs + judge,
            total_cost=total,
            affordable_cases=affordable,
            covers_plan=covers,
            affordable_measure=measure,
            affordable_value=value,
        ),
        lines,
    )


def _amount(cost: float) -> str:
    """A cost to two decimals, or two significant digits when that would show 0.00."""
    return f"{cost:,.2f}" if cost == 0 or cost >= 0.01 else f"{cost:.2g}"


def _plan(args: argparse.Namespace) -> int:
    calls = _call_plan(args)
    cases, result, lines = _planned_cases(args)
    if calls is not None:
        cost, cost_lines = _plan_cost(args, cases, calls)
        result["cost"] = cost
        lines += cost_lines
    _keep(args, result)
    for line in lines:
        _say(line, sys.stdout)
    return 0


def _planned_cases(args: argparse.Namespace) -> tuple[int, dict[str, object], list[str]]:
    """The plan's case count, its JSON result and the lines that explain it."""
    if args.plan_kind == "zero-failure":
        cases = cases_for_zero_failure_claim(args.max_rate, args.confidence)
        return (
            cases,
            {"cases": cases, "max_rate": args.max_rate, "confidence": args.confidence},
            [
                f"{cases} cases with zero failures bound the failure rate at or below "
                f"{args.max_rate:.1%} with {confidence_text(args.confidence)} confidence "
                "(exact one-sided)."
            ],
        )
    if args.plan_kind == "pass-rate":
        cases = cases_for_pass_rate_precision(args.expected, args.half_width, args.confidence)
        return (
            cases,
            {
                "cases": cases,
                "expected": args.expected,
                "half_width": args.half_width,
                "confidence": args.confidence,
            },
            [
                f"{cases} cases give a {confidence_text(args.confidence)} Wilson interval of "
                f"about +/-{args.half_width * 100:.1f} points around a {args.expected:.0%} "
                "pass rate."
            ],
        )
    if args.plan_kind == "paired":
        plan = paired_comparison_cases(
            args.discordant_rate, args.difference, args.margin, args.power, args.confidence
        )
        goal = "non-inferiority" if args.margin is not None else "superiority"
        return (
            plan.cases,
            {"cases": plan.cases, "method": plan.method, "assumptions": plan.assumptions},
            [
                f"{plan.cases} cases for a paired {goal} check. Method: {plan.method}.",
                "Assumes " + "; ".join(plan.assumptions) + ".",
            ],
        )
    difference = detectable_paired_difference(
        args.cases, args.discordant_rate, args.power, args.confidence
    )
    suite = f"With {args.cases} cases and a {args.discordant_rate:.0%} discordant rate, "
    return (
        args.cases,
        {
            "cases": args.cases,
            "discordant_rate": args.discordant_rate,
            "power": args.power,
            "confidence": args.confidence,
            "detectable_difference": difference,
        },
        [
            suite + f"no difference is reliably detectable at {args.power:.0%} power. Add cases."
            if difference is None
            else suite + f"improvements of about {difference * 100:.1f} points or more are "
            f"detectable at {args.power:.0%} power."
        ],
    )


if __name__ == "__main__":
    raise SystemExit(main())
