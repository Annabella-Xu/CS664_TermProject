# Museum Heist with an Intelligent Guard

A realtime, grid-based stealth game built with Python and Pygame. Collect the
treasure chest and reach the exit while avoiding a guard. The game combines
random mazes, a limited player view, a guard flashlight, distance-based footsteps
and nearby treasure-light cues.

The game includes three AI guard strategies for comparison: reactive,
rule-based (finite state machine and A*), and probabilistic (belief tracking,
finite state machine and A*). All receive restricted observations rather than
the player's hidden position. The original demonstration guard remains the
default for backward compatibility.

## Installation and Running

Requires **Python 3.10 or later** (Python 3.12 recommended for Pygame 2.6.1). Pygame 2.6.1 is listed in
[requirements.txt](requirements.txt). Run these commands from the repository root.

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m src
```

### Windows (PowerShell)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m src
```

In the current Mac VS Code workspace, select **Run and Debug > Museum Heist:
play (random maze)**. The included launch configurations use
`.venv/bin/python`; use your environment's Python executable on other platforms.

### Guard strategies

Run from the repository root with the chosen Python environment activated:

```bash
python -m src --seed 664 --guard reactive
python -m src --seed 664 --guard rule
python -m src --seed 664 --guard belief
```

| Strategy | Behavior |
| --- | --- |
| Reactive | Seeded patrol and local greedy pursuit only during direct sight |
| Rule-based | Patrol, chase, investigate and search; A* and last-seen/sound memory |
| Probabilistic | A*, state machine and estimated player-position probabilities |
| Demo (default) | Original demonstration guard with short last-seen memory |

Use `--guard demo` to select the original policy explicitly. The window title
identifies the selected strategy; F2 shows local policy debug information
subject to player visibility. Resetting or generating a new maze recreates
the selected guard policy.

If using a Conda environment named `cs664-game`, run
`conda activate cs664-game` before the commands. For the AI launch configurations,
select that environment (or your project's virtual environment) as the Python
interpreter in VS Code.

## Controls

| Input | Action |
| --- | --- |
| Hold arrow keys / WASD | Move in a cardinal direction |
| Press Shift | Toggle sneak / walk |
| Hold Option (Alt) + a direction | Run; release Option/Alt to restore sneak/walk |
| P | Pause / resume |
| H | Open / close help; help pauses the game |
| V | Mute / unmute footsteps; visual cues remain |
| R | Retry the same layout and reset the guard and clock |
| M | Generate a fresh maze at the current level number |
| N | After escape, advance to a new randomized level |
| F1 | Toggle local flashlight debug outlines |
| F2 | Toggle policy debug information |
| Escape | Quit |

On a Mac, **Option (⌥) is Alt**. The guard keeps moving when the player is idle.
Losing window focus automatically pauses the game and clears held movement
keys. Press **P** to resume. Retrying or changing maps also clears held keys.

## Gameplay

- **Objective:** enter the gold chest's cell to collect it, then reach the cyan
  exit. Contact with the red guard causes capture. Being seen triggers a red
  border and warning, rather than instant capture.
- **Player view:** only the current cell and all eight neighboring cells are
  visible. Previously visited terrain becomes dark again outside this ring.
  Movement remains cardinal, including when running.
- **Movement:** sneak is slow and silent; walk is faster and emits noise;
  run is fastest and louder. Every move resolves one cell, so running cannot
  skip walls, guards or objectives.
- **Guard flashlight:** a forward 90-degree cone reaches up to five tiles.
  Walls and corners block sight. Light entering the player's nearby view can
  reveal an approaching beam while the guard itself is still hidden.
- **Footsteps:** successful guard moves are audible within six traversable
  floor steps. Nearby footsteps are louder, with east/west stereo bearing.
  The sidebar also displays direction and loudness cues.
- **Treasure glow:** a faint warm hint spreads up to four floor steps around
  the chest, weakens around corners and stops at sealed walls. It tints nearby
  visible floor without uncovering distant rooms.
- **Random levels:** each new maze randomizes a 21×15 layout, walls, turns,
  loops, and player/guard/chest/exit positions. Generation checks connectivity
  and objective routes around the initial guard spawn.

## Testing and Reproducible Runs

After activating your Python environment, run the test suite:

```bash
python -m unittest discover -s tests -v
```

The original [environment verification record](results/member-a-verification.txt) contains
**53 passing test methods** covering rules, sensing, map generation, keyboard
controls, rendering, audio events and realtime scheduling. GUI/audio checks use
SDL dummy drivers. In the Mac VS Code workspace, **Tasks: Run Test Task** runs
the included environment test task. Member B adds 62 test methods for A*,
state transitions, belief updates, guard selection, simulation and evaluation
(115 methods in total). The Linux core regression run passed 106 methods and
skipped nine Pygame-dependent methods. Run the full suite with Pygame installed
to verify the graphical integration on your machine.

Start with a fixed random seed or a fixed map:

```bash
python -m src --seed 664
python -m src --map maps/training.txt --waiting-guard
```

A seed reproduces the layout and guard random sequence; identical realtime
outcomes also require the same timed player inputs.

For the separate **legacy environment regression check**:

```bash
python -m src --headless
```

This scripted training-map route uses a stationary guard. It collects the chest
at player action 13 and escapes at action 22. It checks environment rules and
is not a realtime or guard-strategy performance benchmark.

## Automated Evaluation

The saved reference experiment includes 900 simulations: 100 maze seeds
(694–793), three player movement modes and three guard strategies. The
automated player follows a fixed shortest route to the chest and exit.

| Guard | Captured / 300 | Capture rate | Mean capture time (captured runs) |
| --- | ---: | ---: | ---: |
| Reactive | 85 | 28.3% | 7.79 s |
| Rule-based | 114 | 38.0% | 6.48 s |
| Probabilistic | 113 | 37.7% | 6.37 s |

To analyze the archived data (no Pygame or plotting package needed):

```bash
python -m src.evaluation
```

To reproduce the experiment without overwriting the reference results:

```bash
python -m src.simulation --start-seed 694 --trials 100 --max-seconds 60 --output results/reproduction/guard_trials_900.csv
python -m src.evaluation --input results/reproduction/guard_trials_900.csv --output-dir results/reproduction
```

Add `--charts` to the evaluation command if matplotlib is installed. Read
[experimental methods and limitations](results/guard_evaluation_notes.md),
[raw data](results/guard_trials_900.csv), [summary](results/guard_summary.csv)
and [capture-rate chart](results/capture_rates.png). Wall-clock timing is
machine-dependent; the reference timings were measured on Linux, not Mac.

## Project Files and Documentation

```text
.vscode/          Mac VS Code launch and test-task configurations
docs/             Project report, original proposal and development guide
maps/             Fixed training, gallery and corridor maps
results/          Saved verification output and experimental data
src/              Game environment, sensing, timing, guard and presentation
tests/            Environment, AI, simulation, analysis and GUI checks
requirements.txt  Game dependency
```

- [Combined project report (Word)](docs/CS664_Project_Xu_Chen.docx)
- [Original environment report (Word)](docs/CS664_Project_Xu_Annabella.docx)
- [Original proposal (Word)](docs/Project%20Simple%20Proposal.docx)
- [Development guide (Markdown)](docs/member-a-handoff.md): file ownership,
  collaboration workflow, simulation parameters and policy interfaces.
- [Demo guide](docs/member-b-demo.md): launch and presentation checklist.

The Markdown documentation can be edited directly in VS Code or GitHub.

## Team

- Annabella Xu
- Xi Chen

## Known Limitations

The demo and reactive guards can oscillate near walls. The probabilistic guard
uses approximate motion and sound likelihoods, not calibrated probabilities.
The controlled player knows the static map and does not react to guards, so
the simulation results do not represent all human players. Light and sound
use simplified grid-based models. Map connectivity checks establish an initial
route, rather than a guaranteed win against a moving guard.
