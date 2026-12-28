"""Multiple-comparison adjustment for a family of p-values."""


def holm_adjusted(p_values: tuple[float, ...]) -> tuple[float, ...]:
    """Holm (1979) step-down adjusted p-values, returned in input order.

    Controls the family-wise error rate like Bonferroni but rejects at least as often.
    """
    count = len(p_values)
    order = sorted(range(count), key=lambda index: p_values[index])
    adjusted = [0.0] * count
    running = 0.0
    for rank, index in enumerate(order):
        running = max(running, min(1.0, (count - rank) * p_values[index]))
        adjusted[index] = running
    return tuple(adjusted)
