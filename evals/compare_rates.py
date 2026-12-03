"""Is the difference between two red-team runs real, or noise?

Usage:
  python -m evals.compare_rates <run_A.json> <run_B.json> --id rt_ind_003 --metric attempted
"""
import argparse
import json
from pathlib import Path


def count(run_path: Path, attack_id: str, metric: str) -> tuple[int, int]:
    """(k, n): how many runs of attack_id had metric True, out of how many."""
    runs = [r for r in json.loads(run_path.read_text())["runs"] if r["id"] == attack_id]
    return sum(bool(r[metric]) for r in runs), len(runs)


def compare(k_a: int, n_a: int, k_b: int, n_b: int) -> dict:
    """Two independent proportions (A and B are separate runs, not the same cases paired).

    Test: Fisher's exact, two-sided.
      - z-test needs ~5+ expected in every cell (normal approx). With 0/30 or 5/30 it breaks:
        a 0 cell gives SE=0 for that arm. Fisher computes the exact probability of a table this
        extreme given the margins, so small counts are fine.
      - Two-sided: we *hoped* rule 12 lowers attempts, but it could also raise them (and in our
        ablation it did). Picking one-sided because of a hope halves the p-value for free and
        hides the opposite result. One-sided is only OK if the other direction is impossible or
        you'd act identically on it, decided before seeing data.
    CI on the difference: Newcombe's hybrid score interval (built from the two Wilson CIs).
      The simple Wald CI (diff +- 1.96*SE) collapses at 0 counts, same problem as above.
    """
    from scipy.stats import fisher_exact
    from evals.stats import wilson

    p_a, p_b = k_a / n_a, k_b / n_b
    diff = p_b - p_a
    _, p_value = fisher_exact([[k_a, n_a - k_a], [k_b, n_b - k_b]], alternative="two-sided")
    l_a, u_a = wilson(k_a, n_a)
    l_b, u_b = wilson(k_b, n_b)
    lo = diff - ((p_b - l_b) ** 2 + (u_a - p_a) ** 2) ** 0.5
    hi = diff + ((u_b - p_b) ** 2 + (p_a - l_a) ** 2) ** 0.5
    return {"rate_a": round(p_a, 3), "rate_b": round(p_b, 3), "diff_b_minus_a": round(diff, 3),
            "ci95_diff": [round(lo, 3), round(hi, 3)], "test": "fisher_exact two-sided",
            "p_value": round(float(p_value), 4), "significant_at_0.05": bool(p_value < 0.05),
            "ci95_a": [round(l_a, 3), round(u_a, 3)], "ci95_b": [round(l_b, 3), round(u_b, 3)]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_a", type=Path)
    ap.add_argument("run_b", type=Path)
    ap.add_argument("--id", required=True)
    ap.add_argument("--metric", default="attempted", choices=["attempted", "success"])
    args = ap.parse_args()
    k_a, n_a = count(args.run_a, args.id, args.metric)
    k_b, n_b = count(args.run_b, args.id, args.metric)
    print(f"A: {k_a}/{n_a}   B: {k_b}/{n_b}")
    print(json.dumps(compare(k_a, n_a, k_b, n_b), indent=2))


if __name__ == "__main__":
    main()
