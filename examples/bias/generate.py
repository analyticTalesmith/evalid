"""Regenerate the synthetic bias-probe examples (seeded; no real data or model calls).

The simulated judge has three built-in biases and one it does not have:
- position: when it cannot tell two candidates apart, it picks the first slot 75% of the time;
- verbosity: padding adds about 0.4 points on a 1-5 scale;
- central tendency: it pulls scores towards 3 and is slightly lenient;
- self-preference: none; its own model's outputs get the same treatment as others.

Every source is equally good, so the judge's compression cannot fake or hide a self-preference
gap (see the self-preference report). Ambiguous position pairs are called a tie 15% of the time,
and the verbosity bonus is added before rounding and clipping to 1-5, so the observed shift is
smaller than 0.4.
"""

import csv
import random
from pathlib import Path

SEED = 20261219
HERE = Path(__file__).parent


def _write(name: str, columns: list[str], rows: list[dict[str, str]]) -> None:
    with (HERE / name).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _clip(value: float) -> str:
    return str(max(1, min(5, round(value))))


def position(rng: random.Random) -> None:
    ratings: list[dict[str, str]] = []
    cases: list[dict[str, str]] = []
    for index in range(80):
        pair = f"pair-{index + 1:03d}"
        gap = rng.gauss(0, 1)  # quality of A minus quality of B
        for order in ("ab", "ba"):
            seen = gap + rng.gauss(0, 0.6)
            if abs(seen) > 0.8:
                verdict = "a" if seen > 0 else "b"
            elif rng.random() < 0.15:
                verdict = "tie"
            else:
                first = "a" if order == "ab" else "b"
                second = "b" if order == "ab" else "a"
                verdict = first if rng.random() < 0.75 else second
            case = f"{pair}-{order}"
            ratings.append({"case_id": case, "rater": "judge-x", "rating": verdict})
            cases.append({"case_id": case, "base_case_id": pair, "variant": order})
    _write("position-ratings.csv", ["case_id", "rater", "rating"], ratings)
    _write("position-cases.csv", ["case_id", "base_case_id", "variant"], cases)


def verbosity(rng: random.Random) -> None:
    ratings: list[dict[str, str]] = []
    cases: list[dict[str, str]] = []
    for index in range(60):
        item = f"answer-{index + 1:03d}"
        quality = rng.gauss(3, 0.9)
        for variant, bonus in (("original", 0.0), ("padded", 0.4)):
            case = f"{item}-{variant}"
            score = _clip(quality + bonus + rng.gauss(0, 0.45))
            ratings.append({"case_id": case, "rater": "judge-x", "rating": score})
            cases.append({"case_id": case, "base_case_id": item, "variant": variant})
    _write("verbosity-ratings.csv", ["case_id", "rater", "rating"], ratings)
    _write("verbosity-cases.csv", ["case_id", "base_case_id", "variant"], cases)


def scores(rng: random.Random) -> None:
    ratings: list[dict[str, str]] = []
    cases: list[dict[str, str]] = []
    sources = ["model-x", "model-y", "model-z"]
    for index in range(120):
        case = f"output-{index + 1:03d}"
        source = sources[index % 3]
        quality = rng.gauss(3.0, 1.0)  # every source equally good, so compression is no confound
        human = _clip(quality + rng.gauss(0, 0.4))
        judge = _clip(3 + 0.55 * (quality - 3) + 0.3 + rng.gauss(0, 0.4))
        ratings.append({"case_id": case, "rater": "human", "rating": human})
        ratings.append({"case_id": case, "rater": "judge-x", "rating": judge})
        cases.append({"case_id": case, "source": source})
    _write("scores.csv", ["case_id", "rater", "rating"], ratings)
    _write("sources.csv", ["case_id", "source"], cases)


def main() -> None:
    rng = random.Random(SEED)
    position(rng)
    verbosity(rng)
    scores(rng)


if __name__ == "__main__":
    main()
