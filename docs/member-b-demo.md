# AI demonstration checklist

## Before presenting

- Confirm the project branch and activate the working Python environment.
  On Xi's Mac: `conda activate cs664-game`.
- Run `python -m unittest discover -s tests -v` with Pygame installed.
- In VS Code use **Python: Select Interpreter** to select cs664-game or the
  project .venv. Choose an AI launch configuration under Run and Debug, or
  use the terminal commands below. Keep terminal commands as the fallback.
- Run each game once before the presentation. Keep the two evaluation PNGs
  available locally even if the network is unavailable.

## Live demo

```bash
python -m src --seed 664 --guard reactive
python -m src --seed 664 --guard rule
python -m src --seed 664 --guard belief
```

Run one command at a time; close the game before running the next. The common
seed reproduces the initial layout, not human inputs. Title bars identify the
selected policy. Use WASD or arrows, Shift for sneak/walk, Alt for run,
P for pause, R for retry, F2 for local policy debug. On Mac use fn+F2 if needed.
The fog remains active even with debug enabled. Do not claim that a short live
play session is a controlled experiment.

## Suggested 10-minute team presentation

- 0:00–1:00: objective, restricted observations and course connection.
- 1:00–3:00 (Annabella): gameplay, vision, sound, maze and realtime scheduler.
- 3:00–5:30 (Xi): A* and Manhattan heuristic; four-state guard; probability
  prediction and observation update. Explain all three guard strategies.
- 5:30–7:00: short live demo (same seed, one or two strategies; prioritize
  reliability rather than completing the game).
- 7:00–9:00 (Xi): 900 paired trials, capture rates and computational cost.
- 9:00–10:00: limitations, conclusions and questions.

## Key findings to explain

- The two advanced policies outperform the reactive baseline in the reference
  sample (38.0%, 37.7% versus 28.3% captures).
- The rule-based policy has the best overall capture rate by one trial.
  Probabilistic has the highest sneak-mode capture rate (44%) and shortest
  mean capture time among successful captures, but costs more to compute.
- This is a trade-off, not a claim of statistical significance or a perfect
  stealth agent. Player speed and noise both change with movement mode.
- The automated player uses a static route and the guard cannot read the
  hidden player position; results do not generalize to all human play.

## Backup without a graphical display

Show the already saved `results/capture_rates.png` and
`results/capture_time_and_cost.png`. Then run:

```bash
python -m src.evaluation
```

This analyzes the archived 900 trials. To demonstrate live reproducibility,
run a separate small experiment without overwriting archived data:

```bash
python -m src.simulation --start-seed 694 --trials 1 --output results/demo_trials.csv
```

The actual live GUI should be tested on the presentation machine.
