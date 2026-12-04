"""Stats helpers: checked against known values."""
from evals.compare_rates import compare
from evals.stats import cluster_bootstrap, paired_bootstrap_diff, wilson


def test_wilson_zero_successes_is_not_zero_width():
    lo, hi = wilson(0, 15)
    assert lo == 0 and abs(hi - 0.204) < 0.001


def test_wilson_known_value():
    lo, hi = wilson(5, 30)
    assert abs(lo - 0.073) < 0.001 and abs(hi - 0.336) < 0.001


def test_wilson_empty():
    assert wilson(0, 0) == (0.0, 1.0)


def test_fisher_rule12_ablation():
    r = compare(0, 30, 5, 30)
    assert abs(r["p_value"] - 0.0522) < 0.0005 and not r["significant_at_0.05"]
    assert r["ci95_diff"][0] < r["diff_b_minus_a"] < r["ci95_diff"][1]


def test_compare_identical_rates():
    r = compare(3, 30, 3, 30)
    assert r["diff_b_minus_a"] == 0 and r["p_value"] == 1.0


def test_cluster_bootstrap_all_pass_has_no_spread():
    assert cluster_bootstrap({f"c{i}": [True] * 3 for i in range(10)}) == (1.0, 1.0)


def test_cluster_bootstrap_contains_mean():
    cases = {f"c{i}": [i % 4 != 0] * 3 for i in range(40)}  # 75% pass
    lo, hi = cluster_bootstrap(cases)
    assert lo < 0.75 < hi


def test_paired_diff_detects_consistent_improvement():
    a = {f"c{i}": [i >= 10] * 3 for i in range(40)}   # 75%
    b = {f"c{i}": [True] * 3 for i in range(40)}      # 100%
    r = paired_bootstrap_diff(a, b)
    assert r["diff_b_minus_a"] == 0.25 and r["ci95_diff"][0] > 0 and r["cases_b_better"] == 10
