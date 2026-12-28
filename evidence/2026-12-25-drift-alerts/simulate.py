"""How often a nightly drift alert fires, when nothing changed and after a real drop (DR-0058).

The alert fires on a night whose own value is beyond the XmR limits, or whose EWMA is beyond
its limits (lambda 0.2, width 3). The limits come from the baseline runs. Two rules differ from
the plain charts: each run is capped at the XmR limits before it enters the EWMA, and a pass
rate's sigma is at least one case.
"""

import numpy as np

rng = np.random.default_rng(20261225)
SERIES = 20_000
NIGHTS = 90
D2, LAMBDA, WIDTH = 1.128, 0.2, 3.0


def signals(x, base, floor=0.0, cap=True):
    """(xmr, ewma) signals below and above, per series and night after the baseline."""
    center = x[:, :base].mean(1)
    sigma = np.maximum(np.abs(np.diff(x[:, :base], axis=1)).mean(1) / D2, floor)
    low, high = center - 3 * sigma, center + 3 * sigma
    z = center.copy()
    out = {k: np.zeros((len(x), x.shape[1] - base), bool) for k in ("xb", "xa", "eb", "ea")}
    for i in range(x.shape[1]):
        entering = np.clip(x[:, i], low, high) if cap else x[:, i]
        z = LAMBDA * entering + (1 - LAMBDA) * z
        if i < base:
            continue
        s = WIDTH * sigma * np.sqrt(LAMBDA / (2 - LAMBDA) * (1 - (1 - LAMBDA) ** (2 * (i + 1))))
        out["xb"][:, i - base] = x[:, i] < low - 1e-12
        out["xa"][:, i - base] = x[:, i] > high + 1e-12
        out["eb"][:, i - base] = z < center - s - 1e-12
        out["ea"][:, i - base] = z > center + s + 1e-12
    return out


def within(hit, nights):
    return 100 * hit[:, :nights].any(1).mean()


def row(label, x, base):
    s = signals(x, base)
    worse, either = s["xb"] | s["eb"], s["xb"] | s["eb"] | s["xa"] | s["ea"]
    cells = "  ".join(
        f"{n}: {within(s['xb'], n):4.1f} {within(s['eb'], n):4.1f} {within(worse, n):4.1f} "
        f"{within(either, n):4.1f}"
        for n in (7, 30, 90)
    )
    print(f"{label:34s} {cells}")


def normal(base, shift=0.0):
    x = rng.normal(0, 1, (SERIES, base + NIGHTS))
    x[:, base:] -= shift
    return x


def suite(cases, flaky, rate, drop=0, one_night=0):
    """Pass rates of a fixed suite where `flaky` cases each fail at `rate` and the rest pass.
    From the first night after 20 baseline runs, `drop` more fail; `one_night` more, once."""
    failed = rng.binomial(flaky, rate, (SERIES, 20 + NIGHTS))
    failed[:, 20:] += drop
    failed[:, 20] += one_night
    return 1 - failed / cases


def below(x, cases, plain=False):
    s = signals(x, 20, 0 if plain else 1 / cases, cap=not plain)
    return s["xb"] | s["eb"]


print("% of series with at least one alarm within 7, 30 and 90 nights")
print("columns: XmR below, EWMA below, either chart below, either chart in either direction\n")
print("Nothing changed")
for base in (8, 20, 30, 60):
    row(f"normal, {base} baseline runs", normal(base), base)
print("\nA sustained drop starting the first night after the baseline")
for base in (20, 30):
    for shift in (1, 2, 3):
        row(f"{shift} sigma, {base} baseline runs", normal(base, shift), base)
print("\nOf the nights from the 11th to the 90th after a sustained drop, % that alarm")
for shift in (1, 2, 3):
    s = signals(normal(20, shift), 20)
    print(f"{shift} sigma, 20 baseline runs: {100 * (s['xb'] | s['eb'])[:, 10:].mean():.1f}")

SUITES = (
    (60, 1, 0.02),
    (60, 1, 0.05),
    (60, 2, 0.05),
    (60, 5, 0.1),
    (60, 6, 0.2),
    (60, 12, 0.5),
    (200, 5, 0.1),
    (200, 40, 0.5),
    (20, 1, 0.05),
    (20, 4, 0.5),
)
print("\nPass rates, alerting below, 20 baseline runs. Plain charts / the alert's rule")
print("Nothing changed: % with an alarm within 30 nights")
for n, k, q in SUITES:
    x = suite(n, k, q)
    print(
        f"{n} cases, {k} fail at {q}: {within(below(x, n, True), 30):.1f} / "
        f"{within(below(x, n), 30):.1f}"
    )
print("A lasting drop of 1, 2, 3 and 5 cases: % with an alarm within 7 nights")
for n, k, q in SUITES:
    cells = []
    for drop in (1, 2, 3, 5):
        x = suite(n, k, q, drop)
        cells.append(f"{within(below(x, n, True), 7):.0f} / {within(below(x, n), 7):.0f}")
    print(f"{n} cases, {k} fail at {q}: " + "   ".join(cells))
print("One night with 20 more failures: mean alarms in the 14 nights after it")
for n, k, q in ((60, 5, 0.1), (60, 12, 0.5)):
    x = suite(n, k, q, one_night=20)
    after = [below(x, n, plain)[:, 1:15].sum(1).mean() for plain in (True, False)]
    print(f"{n} cases, {k} fail at {q}: {after[0]:.2f} / {after[1]:.2f}")
s = signals(suite(60, 5, 0.1), 20, 0.5 / 60)
print("With half a case as the smallest sigma, nothing changed, % with an alarm within 30 nights")
print(f"60 cases, 5 fail at 0.1: {within(s['xb'] | s['eb'], 30):.1f}")
