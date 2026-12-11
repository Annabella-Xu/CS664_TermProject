"""Analyze balanced, paired guard trials; optional charts require matplotlib."""
from __future__ import annotations

import argparse
import csv
import math
from collections import Counter
from pathlib import Path
from statistics import mean

from .contracts import MoveMode
from .strategies import STRATEGIES

MODES = tuple(mode.value for mode in MoveMode)
OUTCOMES = ("captured", "escaped", "timeout")
LABELS = {"reactive": "Reactive", "rule": "Rule-based", "belief": "Probabilistic"}


def load_trials(path):
    """Read CSV, rejecting incomplete or inconsistent paired experiments."""
    with Path(path).open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    if not rows:
        raise ValueError("No trial data")
    seen = set()
    routes = {}
    for row in rows:
        seed = int(row["map_seed"])
        mode, strategy = row["player_mode"], row["strategy"]
        key = (seed, mode, strategy)
        if key in seen or mode not in MODES or strategy not in STRATEGIES:
            raise ValueError(f"Invalid or duplicate trial: {key}")
        seen.add(key)
        if row["outcome"] not in OUTCOMES:
            raise ValueError("Unknown outcome")
        if int(row["guard_seed"]) != seed:
            raise ValueError("Guard seeds do not match the experiment design")
        for name in ("elapsed_seconds", "decision_ms_total", "notice_ms_total"):
            row[name] = float(row[name])
            if not math.isfinite(row[name]) or row[name] < 0:
                raise ValueError(f"Invalid {name}")
        if row["elapsed_seconds"] <= 0:
            raise ValueError("Elapsed time must be positive")
        for name in ("guard_decisions", "observation_updates", "planned_player_moves",
                     "player_moves"):
            row[name] = int(row[name])
            if row[name] < 0:
                raise ValueError(f"Invalid {name}")
        if not row["guard_decisions"] <= row["observation_updates"]:
            raise ValueError("More decisions than observation updates")
        if row["player_moves"] > row["planned_player_moves"]:
            raise ValueError("More moves than planned")
        if row["outcome"] == "escaped" and (
            row["artifact_collected"] != "True" or
            row["player_moves"] != row["planned_player_moves"]
        ):
            raise ValueError("Escape inconsistent with the controlled route")
        routes.setdefault(seed, set()).add(row["planned_player_moves"])
    expected = {(seed, mode, strategy) for seed in routes
                for mode in MODES for strategy in STRATEGIES}
    if seen != expected or any(len(lengths) != 1 for lengths in routes.values()):
        raise ValueError("Experiment must contain all nine conditions for every seed")
    return rows


def summarize(rows):
    """Report counts, conditional capture time and weighted computational cost."""
    summary = []
    for mode in ("all",) + MODES:
        for strategy in STRATEGIES:
            group = [r for r in rows if r["strategy"] == strategy
                     and (mode == "all" or r["player_mode"] == mode)]
            counts = Counter(r["outcome"] for r in group)
            n = len(group)
            captures = [r["elapsed_seconds"] for r in group
                        if r["outcome"] == "captured"]
            decision_total = sum(r["decision_ms_total"] for r in group)
            notice_total = sum(r["notice_ms_total"] for r in group)
            decisions = sum(r["guard_decisions"] for r in group)
            notices = sum(r["observation_updates"] for r in group)
            duration = sum(r["elapsed_seconds"] for r in group)
            summary.append({
                "player_mode": mode, "strategy": strategy, "trials": n,
                "captured": counts["captured"], "escaped": counts["escaped"],
                "timeout": counts["timeout"],
                "capture_rate_pct": 100 * counts["captured"] / n,
                "escape_rate_pct": 100 * counts["escaped"] / n,
                "timeout_rate_pct": 100 * counts["timeout"] / n,
                "mean_capture_time_s": mean(captures) if captures else None,
                "mean_decision_ms": decision_total / decisions if decisions else None,
                "mean_notice_ms": notice_total / notices if notices else None,
                "policy_ms_per_sim_second": (decision_total + notice_total) / duration,
            })
    return summary


def paired_comparisons(rows):
    """Compare capture outcomes in the very same seed/mode condition."""
    by_key = {(int(r["map_seed"]), r["player_mode"], r["strategy"]):
              r["outcome"] == "captured" for r in rows}
    seeds = sorted({key[0] for key in by_key})
    results = []
    for mode in ("all",) + MODES:
        for baseline, candidate in (("reactive", "rule"), ("reactive", "belief"),
                                    ("rule", "belief")):
            wins = losses = ties = 0
            for seed in seeds:
                for m in MODES if mode == "all" else (mode,):
                    a, b = by_key[seed, m, baseline], by_key[seed, m, candidate]
                    wins += b and not a
                    losses += a and not b
                    ties += a == b
            n = wins + losses + ties
            results.append({"player_mode": mode, "baseline": baseline,
                            "candidate": candidate, "pairs": n,
                            "candidate_only_capture": wins,
                            "baseline_only_capture": losses,
                            "same_capture_status": ties,
                            "capture_rate_difference_pp": 100 * (wins - losses) / n})
    return results


def write_csv(path, rows):
    with Path(path).open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def make_charts(summary, output):
    """Presentation-ready PNGs, using the exact exported summary values."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = ["#64748b", "#227c9d", "#d97706"]
    groups = ("all",) + MODES
    lookup = {(r["player_mode"], r["strategy"]): r for r in summary}
    fig, ax = plt.subplots(figsize=(10, 5.5), layout="constrained")
    width = 0.24
    for i, strategy in enumerate(STRATEGIES):
        values = [lookup[g, strategy]["capture_rate_pct"] for g in groups]
        bars = ax.bar([j + (i - 1) * width for j in range(4)], values,
                      width, label=LABELS[strategy], color=colors[i])
        ax.bar_label(bars, fmt="%.1f%%", fontsize=10, padding=3)
    ax.set_xticks(range(4), ["Overall", "Sneak", "Walk", "Run"])
    ax.set_ylim(0, 110)
    ax.set_ylabel("Capture rate (%)")
    ax.set_title("Guard capture rate by player movement mode", loc="left",
                 weight="bold", fontsize=15)
    ax.legend(loc="upper right", frameon=False, ncol=3)
    ax.grid(axis="y", alpha=0.18)
    ax.set_axisbelow(True)
    fig.savefig(output / "capture_rates.png", dpi=180)
    plt.close(fig)

    overall = [lookup["all", s] for s in STRATEGIES]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), layout="constrained")
    for ax, metric, ylabel, title in (
        (axes[0], "mean_capture_time_s", "Simulation seconds", "Time to capture | captured runs only"),
        (axes[1], "policy_ms_per_sim_second", "Milliseconds / simulation second",
         "Total policy processing cost"),
    ):
        values = [r[metric] for r in overall]
        bars = ax.bar(range(3), [v if v is not None else 0 for v in values], color=colors)
        ax.bar_label(bars, labels=["N/A" if v is None else f"{v:.3g}" for v in values],
                     fontsize=10, padding=3)
        ax.set_xticks(range(3), [LABELS[s] for s in STRATEGIES], rotation=10)
        ax.set_ylabel(ylabel)
        ax.set_title(title, fontsize=12, weight="bold")
        ax.set_ylim(0, max([v or 0 for v in values] + [0.001]) * 1.25)
        ax.grid(axis="y", alpha=0.18)
        ax.set_axisbelow(True)
    fig.savefig(output / "capture_time_and_cost.png", dpi=180)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("results/guard_trials_900.csv"))
    parser.add_argument("--output-dir", type=Path, default=Path("results"))
    parser.add_argument("--charts", action="store_true", help="Write PNGs (requires matplotlib)")
    args = parser.parse_args()
    try:
        rows = load_trials(args.input)
    except (OSError, KeyError, ValueError) as error:
        parser.error(str(error))
    summary = summarize(rows)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(args.output_dir / "guard_summary.csv", summary)
    write_csv(args.output_dir / "guard_paired.csv", paired_comparisons(rows))
    for r in summary[:3]:
        print(f"{r['strategy']:8s}: {r['captured']}/{r['trials']} captured "
              f"({r['capture_rate_pct']:.1f}%)")
    if args.charts:
        make_charts(summary, args.output_dir)
    print(f"Analyzed {len(rows)} trials; summaries saved to {args.output_dir}")


if __name__ == "__main__":
    main()
