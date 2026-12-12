# Guard evaluation — 900 paired trials

## Reproduction

Run from repository root, with Python 3.10+ (reference run: Python 3.12.16, Linux x86-64).
The following commands do not require Pygame. Charts additionally require matplotlib
(reference: 3.10.8; optional, not a game dependency).

```bash
python -m src.simulation --start-seed 694 --trials 100 --max-seconds 60 --output results/guard_trials_900.csv
python -m src.evaluation --input results/guard_trials_900.csv --output-dir results
# Optional, if matplotlib is installed:
python -m src.evaluation --input results/guard_trials_900.csv --output-dir results --charts
```

The archived CSV and charts come from the Linux reference run, not from a Mac.
Wall-clock timings are hardware/load-dependent; outcomes and simulated time
are deterministic for the same code, Python environment and seeds. Keep a
separate output directory if comparing another machine's timings.

## Design

The archived preliminary file `guard_trials.csv` contains 18 runs across seeds
664 and 665. This small sample was used for preliminary verification.
The formal evaluation uses seeds 694–793 inclusive and is archived separately
in `guard_trials_900.csv`. Each of the 100 seeds appears in all nine combinations
of three guard strategies and three player movement modes, giving 900 trials
(300 per strategy, 100 per strategy-mode cell). The guard RNG uses the map
seed. Each run creates a fresh environment and policy. A deterministic automated
player uses an A* route from its start to the artifact and then from the
artifact to the exit. It knows the static map and objective locations but
does not adapt to guard positions. All strategies receive only restricted
GuardObservation inputs. RealtimeGame uses the same fixed 60-Hz step,
movement intervals, sensory rules and capture semantics as the interactive
game. Each episode ends at capture, escape or 60 simulated seconds.

## Overall results

| Strategy | Captures / trials | Capture rate | Escapes | Timeouts | Mean time to capture (s) | Mean choose_action (ms) | Total policy ms / simulated second |
|---|---:|---:|---:|---:|---:|---:|---:|
| Reactive | 85 / 300 | 28.3% | 215 | 0 | 7.79 | 0.00334 | 0.0238 |
| Rule-based | 114 / 300 | 38.0% | 186 | 0 | 6.48 | 0.0304 | 0.120 |
| Probabilistic | 113 / 300 | 37.7% | 187 | 0 | 6.37 | 0.108 | 4.82 |

Capture rate = captured runs / all runs. Mean capture time includes only
captured runs, so it is not a matched comparison of time on identical
capture outcomes. Mean decision cost is total elapsed time in choose_action
divided by the total number of decisions. Total policy processing cost also
includes scheduler calls to notice, divided by total simulated seconds.
Internal notice calls within choose_action are counted in decision time only.
Timing excludes environment sensing and rendering, and is a single-run
wall-clock measurement, not a controlled hardware benchmark.

## Capture rate by movement mode

| Strategy | Sneak | Walk | Run |
|---|---:|---:|---:|
| Reactive | 37% | 22% | 26% |
| Rule-based | 41% | 35% | 38% |
| Probabilistic | 44% | 32% | 37% |

Relative to reactive, rule-based gains 9.67 percentage points overall and
probabilistic gains 9.33 pp. On matched seed/mode pairs, rule-based captures
where reactive does not in 36 cases and loses in 7; probabilistic versus
reactive wins in 31 and loses in 3. Comparing the advanced strategies,
probabilistic wins 7 and loses 8 (285 ties in capture status). Its sneak
capture rate is 3 pp above rule-based; its overall capture rate is 0.33 pp
below rule-based. These are descriptive comparisons, not claims of statistical
significance.

## Interpretation and limitations

The two advanced policies improve capture rates relative to the simple
reactive baseline in this experiment. The rule-based policy has the highest
overall capture rate and substantially lower processing cost than the
probabilistic policy. The latter has the highest capture rate for the silent
sneak mode and the shortest conditional mean capture time, but does not
universally outperform the simpler policy. Belief tracking offers a
mechanism for using negative visual evidence and uncertain sound, rather
than proof of a universally superior strategy.

The fixed player route is not representative of all human players. Movement
mode changes both speed and noise; separate sound and speed effects cannot
be inferred. The reactive baseline differs in memory, pathfinding and alert
behavior, so the experiment compares complete policies, not one isolated
algorithm. The same maze seeds are reused across conditions; observations
are paired and cannot be treated as 900 independent draws. Timing is
machine-dependent and the benchmark was not run in an isolated process
environment. Do not tune the guard against these formal results and then
report the same sample as independent validation.

## Files

- guard_trials_900.csv — each individual trial
- guard_summary.csv — 12 aggregate rows (overall and three movement modes)
- guard_paired.csv — 12 paired comparisons
- capture_rates.png — presentation chart
- capture_time_and_cost.png — presentation chart
- guard_evaluation_notes.md — methods, reference environment, interpretation
