"""How often a 20% latency or cost limit reads "exceeded" or "within" (DR-0057).

Each case has its own typical value (lognormal, sigma 1), and each run multiplies it by noise.
Two paired tests are compared, both two-sided at 95%:
  mean     t test on each case's excess over the limit, b - 1.2 a (Fieller's test for the
           ratio of means)
  typical  t test on log(b / a) - log(1.2) (the ratio of geometric means)

Run: uv run python evidence/2026-12-25-gate-limits/simulate.py
"""

import numpy as np
from scipy import stats

LIMIT = 1.2
REPLICATES = 20_000
SIZES = (5, 10, 20, 60, 200)
rng = np.random.default_rng(20261225)


def noise(kind: str, shape: tuple[int, int]) -> np.ndarray:
    """Multiplicative noise with mean 1 in both runs, so the true ratio is the one set."""
    if kind == "steady":
        return rng.lognormal(-0.02, 0.2, shape)
    if kind == "noisy":
        return rng.lognormal(-0.32, 0.8, shape)
    spikes = np.where(rng.random(shape) < 0.02, 20.0, 1.0) / (1 + 0.02 * 19)
    return rng.lognormal(-0.02, 0.2, shape) * spikes


def rates(kind: str, n: int, ratio: float) -> dict[str, tuple[float, float]]:
    typical = rng.lognormal(0, 1, (REPLICATES, n))
    a = typical * noise(kind, (REPLICATES, n))
    b = ratio * typical * noise(kind, (REPLICATES, n))
    critical = stats.t.ppf(0.975, n - 1)
    found = {}
    for name, excess in (("mean", b - LIMIT * a), ("typical", np.log(b / a) - np.log(LIMIT))):
        t = excess.mean(1) / (excess.std(1, ddof=1) / np.sqrt(n))
        found[name] = (float((t > critical).mean()), float((t < -critical).mean()))
    return found


def slow_tail(n: int) -> dict[str, float]:
    """5% of the candidate's cases become 20 times slower; the rest are unchanged."""
    typical = rng.lognormal(0, 1, (REPLICATES, n))
    a = typical * noise("steady", (REPLICATES, n))
    slow = np.where(rng.random((REPLICATES, n)) < 0.05, 20, 1)
    b = typical * noise("steady", (REPLICATES, n)) * slow
    critical = stats.t.ppf(0.975, n - 1)
    out = {}
    for name, excess in (("mean", b - LIMIT * a), ("typical", np.log(b / a) - np.log(LIMIT))):
        t = excess.mean(1) / (excess.std(1, ddof=1) / np.sqrt(n))
        out[f"{name} exceeded"] = float((t > critical).mean())
        out[f"{name} within"] = float((t < -critical).mean())
    return out


def rare_drops(n: int, limit: float, guarded: bool, jitter: float = 0, real: bool = True) -> float:
    """How often a score limit reads "within" when the true mean decrease is the limit, and
    comes from a few cases falling from 1 to 0. `guarded` counts one extra full drop. Every
    score also varies by `jitter` (SD). Without `real`, nothing drops."""
    d = -(rng.random((REPLICATES, n)) < limit * real).astype(float)
    d += rng.normal(0, jitter, d.shape) if jitter else 0

    def highest_decrease(x: np.ndarray) -> np.ndarray:
        size = x.shape[1]
        return -x.mean(1) + stats.t.ppf(0.975, size - 1) * x.std(1, ddof=1) / np.sqrt(size)

    upper = highest_decrease(d)
    if guarded:
        extra = highest_decrease(np.hstack([d, -np.ones((REPLICATES, 1))]))
        upper = np.maximum(upper, extra)
    return float((upper <= limit + 1e-9).mean())


print("Rates in %, as exceeded / within. At a true ratio of 1.2 both are errors (nominal 2.5).")
print(f"{'noise':8}{'ratio':>6}{'cases':>6}{'mean':>16}{'typical':>16}")
for kind in ("steady", "noisy", "spikes"):
    for ratio in (1.0, 1.2, 1.5, 2.0):
        for n in SIZES:
            r = rates(kind, n, ratio)
            cells = "".join(f"{100 * e:9.1f} /{100 * w:5.1f}" for e, w in r.values())
            print(f"{kind:8}{ratio:6.1f}{n:6}{cells}")
print("\n5% of cases become 20 times slower (the mean roughly doubles):")
for n in SIZES:
    print(n, {k: f"{100 * v:.1f}%" for k, v in slow_tail(n).items()})
print("\nScore limit with rare full drops, true decrease at the limit: false 'within' in %")
print("(nominal 2.5), as plain t interval / with one extra full drop:")
for limit in (0.02, 0.05, 0.1):
    cells = (
        f"n={n}: {100 * rare_drops(n, limit, False):.1f} / {100 * rare_drops(n, limit, True):.1f}"
        for n in (10, 20, 40, 60, 100, 200, 400)
    )
    print(f"limit {limit}  " + "  ".join(cells))
print("\nThe same at limit 0.05 when every score also varies a little (guarded), and how often")
print("a suite with no real change reads 'within':")
for jitter in (0.001, 0.01, 0.03, 0.1, 0.2):
    cells = (
        f"n={n}: {100 * rare_drops(n, 0.05, True, jitter):.1f} / "
        f"{100 * rare_drops(n, 0.05, True, jitter, real=False):.1f}"
        for n in (10, 20, 40, 60, 100, 200, 400)
    )
    print(f"SD {jitter}  " + "  ".join(cells))
