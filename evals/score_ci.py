"""Pass rates with 95% CIs over several eval runs, and a paired comparison of two versions.

Usage:
  python -m evals.score_ci evals/results/agent_golden_v1_*_v4_*.json
  python -m evals.score_ci --a <runs of version A...> --b <runs of version B...>
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

from evals.stats import cluster_bootstrap, paired_bootstrap_diff, wilson


def load(paths: list[Path]) -> tuple[dict[str, list[bool]], dict[str, str], list[dict]]:
    """case id -> [pass per run], case id -> category, run metadata. Skips partial runs (--ids)."""
    runs = [json.loads(p.read_text()) for p in paths]
    full = max(len(r["cases"]) for r in runs)
    per_case, cat, meta = defaultdict(list), {}, []
    for p, r in zip(paths, runs):
        if len(r["cases"]) < full:
            print(f"  skip {p.name}: partial run ({len(r['cases'])}/{full} cases)")
            continue
        meta.append({"file": p.name, "prompt_version": r["prompt_version"], "model": r["model"]})
        for c in r["cases"]:
            per_case[c["id"]].append(bool(c["pass"]))
            cat[c["id"]] = c["category"]
    return dict(per_case), cat, meta


def report(per_case: dict[str, list[bool]], cat: dict[str, str], meta: list[dict]) -> dict:
    versions = sorted({(m["model"], m["prompt_version"]) for m in meta})
    print(f"{len(meta)} runs x {len(per_case)} cases   {versions}")
    by_cat = defaultdict(dict)
    for cid, v in per_case.items():
        by_cat[cat[cid]][cid] = v
    by_cat["ALL"] = per_case
    out = {}
    print(f"{'category':<16}{'cases':>6}{'runs':>6}{'pass':>8}   95% CI (cluster bootstrap)")
    for c, cases in sorted(by_cat.items(), key=lambda kv: kv[0] == "ALL"):
        flat = [x for v in cases.values() for x in v]
        rate = sum(flat) / len(flat)
        lo, hi = cluster_bootstrap(cases)
        if lo == hi == rate:  # all pass or all fail: bootstrap has no spread -> fall back to Wilson on cases
            k = sum(sum(v) == len(v) for v in cases.values())
            lo, hi = wilson(k, len(cases))
            note = " (Wilson, n=cases)"
        else:
            note = ""
        out[c] = {"cases": len(cases), "case_runs": len(flat), "pass": round(rate, 3), "ci95": [round(lo, 3), round(hi, 3)]}
        print(f"{c:<16}{len(cases):>6}{len(flat):>6}{rate:>8.1%}   [{lo:.1%}, {hi:.1%}]{note}")
    flaky = {cid: f"{sum(v)}/{len(v)}" for cid, v in per_case.items() if 0 < sum(v) < len(v)}
    always_fail = [cid for cid, v in per_case.items() if not any(v)]
    print("flaky (pass some runs):", flaky or "none")
    print("fail every run:", always_fail or "none")
    out["flaky"], out["always_fail"] = flaky, always_fail
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*", type=Path)
    ap.add_argument("--a", nargs="+", type=Path, help="runs of version A (baseline)")
    ap.add_argument("--b", nargs="+", type=Path, help="runs of version B (candidate)")
    args = ap.parse_args()
    if args.files:
        report(*load(args.files))
    if args.a and args.b:
        print("\n=== A ===")
        a, cat, ma = load(args.a)
        report(a, cat, ma)
        print("\n=== B ===")
        b, cat_b, mb = load(args.b)
        report(b, cat_b, mb)
        print("\n=== B - A (paired by case) ===")
        print(json.dumps(paired_bootstrap_diff(a, b), indent=2))


if __name__ == "__main__":
    main()
