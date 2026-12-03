"""Small stats helpers for eval scores. No agent/model imports, so it loads instantly."""
import random


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for k successes in n trials.
    Normal approx (p +- z*sqrt(p(1-p)/n)) gives 0 +- 0 at k=0, i.e. fake certainty.
    Wilson shrinks toward 0.5 for small n, so 0/15 -> ~[0, 0.20] instead of [0, 0]."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    denom = 1 + z**2 / n
    center = (p + z**2 / (2 * n)) / denom
    half = z * ((p * (1 - p) / n + z**2 / (4 * n**2)) ** 0.5) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def cluster_bootstrap(per_case: dict[str, list[bool]], iters: int = 10_000, seed: int = 0) -> tuple[float, float]:
    """95% CI for the overall pass rate when each case was run several times.

    Runs of the SAME case are correlated (an easy case passes every time), so treating
    41 cases x 3 runs as 123 independent trials makes the CI too narrow. Resample CASES
    (with replacement), keep all runs of each picked case, recompute the mean."""
    rng = random.Random(seed)
    rates = [sum(v) / len(v) for v in per_case.values()]
    n = len(rates)
    means = sorted(sum(rng.choice(rates) for _ in range(n)) / n for _ in range(iters))
    return means[int(0.025 * iters)], means[int(0.975 * iters) - 1]


def paired_bootstrap_diff(a: dict[str, list[bool]], b: dict[str, list[bool]],
                          iters: int = 10_000, seed: int = 0) -> dict:
    """Is version B better than A on the SAME cases? Paired: resample case ids, take
    mean(B rate - A rate) for those cases. Pairing removes case difficulty from the noise,
    so it's much more sensitive than comparing two independent CIs."""
    ids = sorted(set(a) & set(b))
    d = [sum(b[i]) / len(b[i]) - sum(a[i]) / len(a[i]) for i in ids]
    rng = random.Random(seed)
    n = len(d)
    means = sorted(sum(rng.choice(d) for _ in range(n)) / n for _ in range(iters))
    obs = sum(d) / n
    # two-sided bootstrap p: how often the resampled diff lands on the other side of 0
    p = min(1.0, 2 * min(sum(m <= 0 for m in means), sum(m >= 0 for m in means)) / iters)
    return {"n_cases": n, "diff_b_minus_a": round(obs, 3),
            "ci95_diff": [round(means[int(0.025 * iters)], 3), round(means[int(0.975 * iters) - 1], 3)],
            "p_value_bootstrap": round(p, 4),
            "cases_b_better": sum(x > 0 for x in d), "cases_a_better": sum(x < 0 for x in d)}
