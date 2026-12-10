# Museum Heist with an Intelligent Guard

A realtime, grid-based stealth game built with Python and Pygame. Collect the
treasure chest and reach the exit while avoiding a guard. The game combines
random mazes, a limited player view, a guard flashlight, distance-based footsteps
and nearby treasure-light cues.

The interactive guard uses seeded patrol, greedy pursuit of a visible player,
and brief investigation of the last seen position. Its policy receives
restricted observations rather than the player's hidden position.

## Installation and Running

Requires **Python 3.10 or later**. Pygame 2.6.1 is listed in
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

The [saved verification record](results/member-a-verification.txt) contains
**53 passing test methods** covering rules, sensing, map generation, keyboard
controls, rendering, audio events and realtime scheduling. GUI/audio checks use
SDL dummy drivers. In the Mac VS Code workspace, **Tasks: Run Test Task** runs
the included environment test task.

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

## Project Files and Documentation

```text
.vscode/          Mac VS Code launch and test-task configurations
docs/             Project report, original proposal and development guide
maps/             Fixed training, gallery and corridor maps
results/          Saved verification output
src/              Game environment, sensing, timing, guard and presentation
tests/            Environment, sensing, map, GUI/audio and realtime checks
requirements.txt  Game dependency
```

- [Project report (Word)](docs/CS664_Project_Xu_Annabella.docx)
- [Original proposal (Word)](docs/Project%20Simple%20Proposal.docx)
- [Development guide (Markdown)](docs/member-a-handoff.md): file ownership,
  collaboration workflow, simulation parameters and policy interfaces.

The Markdown documentation can be edited directly in VS Code or GitHub.

## Team

- Annabella Xu
- Xi Chen

## Known Limitations

The current guard is a demonstration policy using patrol and local greedy
pursuit; it can oscillate near walls. Light and sound use simplified grid-based
models. Map connectivity checks establish an initial route, rather than a
guaranteed win against a moving guard.
