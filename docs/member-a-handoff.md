# Development Guide

This Markdown document contains implementation ownership, collaboration
practices and interfaces for **Annabella Xu** and **Xi Chen**. It can be edited
directly in VS Code or GitHub. See the [README](../README.md) for installation,
controls, gameplay and test commands.

## Team and Implementation Ownership

| Team member | Documented implementation contributions |
| --- | --- |
| Annabella Xu | Game environment and rules, real-time scheduling, vision and sound, controls, rendering and audio, random maze generation, fixed maps, environment/integration tests, and the report's gameplay, environment and testing sections. |
| Xi Chen | A* pathfinding, guard state machine, probabilistic tracking, strategy selection, automated simulations, AI/integration tests, experimental evaluation, the report's AI and results sections, and integration of the final report. |

The following table covers files present in this version of the project.

| Files | Current implementation owner | Responsibility |
| --- | --- | --- |
| `src/contracts.py`, `src/environment.py` | Annabella Xu | Observation/action contracts, true state, rules and contact |
| `src/realtime.py`, `src/__main__.py` | Annabella Xu | Independent actor timing, controls and application loop |
| `src/sensors.py` | Annabella Xu | Player view, guard sight, sound and treasure-light cues |
| `src/maze.py`, `maps/` | Annabella Xu | Seeded generated mazes and fixed map fixtures |
| `src/renderer.py`, `src/audio.py` | Annabella Xu | Pygame presentation, flashlight/fog, warnings and footfalls |
| `src/demo_guard.py`, `src/stub_guard.py` | Annabella Xu | Moving demonstration policy and stationary test fixture |
| `tests/` (original four modules), `results/member-a-verification.txt` | Annabella Xu | Rule, sensing, map, realtime and GUI/audio verification |
| `src/pathfinding.py`, `src/guard_policies.py`, `src/belief.py`, `src/strategies.py` | Xi Chen | AI decision policies and tracking |
| `src/simulation.py`, `src/evaluation.py`, new AI tests and evaluation results | Xi Chen | Reproducible simulations, analysis and verification |
| `src/__main__.py` (strategy selector only) | Xi Chen, integrated with Annabella Xu's entry point | CLI selection and policy reset |
| `.vscode/` | Annabella Xu | Mac launch and test-task configurations |
| Project report, proposal and README | Annabella Xu and Xi Chen | Annabella: gameplay, environment and testing sections; Xi: AI and results sections and final report integration |

## Collaboration Workflow

1. Start from the latest `main`, which contains the integrated environment and
   guard AI.
2. Coordinate edits to `contracts.py`, `environment.py` and `realtime.py` between
   Annabella Xu and Xi Chen before changing fields, timing or capture semantics.
3. Keep changes focused on the relevant modules. Use the stationary guard and
   fixed maps to isolate environment behavior from policy decisions.
4. Review the diff and run the relevant checks before sharing changes. Use pull
   requests to review integration changes between branches.
5. Verify that policy input contains only permitted observations. Keep rendering
   and true-state debugging separate from decision inputs.
6. Update the README when controls or run commands change, and this guide when
   interfaces, ownership or simulation parameters change. Report only results
   supported by saved output.

## Realtime Scheduling and Contact

`RealtimeGame.update(seconds, direction, mode, paused=False)` accumulates
1/60-second fixed ticks. It accepts finite, nonnegative deltas and caps each
frame at 0.25 seconds. Paused time does not accumulate. GUI focus loss pauses
and clears held keys; P and H provide explicit pause/help controls.

Each tick advances simulation and cue time. Player movement and guard movement
have independent cooldowns, so the guard moves while the player is idle. When
both are due, the player moves and terminal conditions are checked first,
followed by guard observation/action and terminal checks.

| Actor or mode | Nominal interval per cell | Noise |
| --- | --- | --- |
| Player sneak | 0.42s | Silent |
| Player walk | 0.25s | Radius 4 floor steps |
| Player run | 0.16s | Radius 7 floor steps |
| Guard patrol | 0.32s | Successful moves emit footsteps |
| Guard sighting/pursuit | 0.21s | Successful moves emit footsteps |

Intervals round to fixed ticks. Running consists of faster one-cell moves,
with a cooldown even on a blocked attempt. Capture is same-cell contact,
checked after every atomic move, and takes precedence over pickup/escape.
Collecting the chest is automatic. Reaching the exit with it immediately ends
the game; no subsequent guard action occurs. Terminal games freeze until reset.

`Environment.move_player` and `move_guard` resolve atomic steps;
`advance_time` expires cues. The legacy `step`, `step_player` and `step_guard`
methods support older deterministic fixtures, including the headless training
route. The interactive game uses the realtime scheduler.

## Policy Interface

The existing stationary fixture provides a minimal integration example:

```python
from src.contracts import Action, MoveMode
from src.environment import Environment, Scenario
from src.realtime import RealtimeGame
from src.stub_guard import WaitingGuard

env = Environment(Scenario.load("maps/training.txt"))
game = RealtimeGame(env, WaitingGuard())
game.update(1 / 60, direction=Action.RIGHT, mode=MoveMode.WALK)
```

A policy implements `choose_action(observation)` and returns an `Action`.
The scheduler calls it when guard movement is due. `GuardObservation` contains:

- `simulation_time`: elapsed simulation seconds.
- `turn`: the legacy player-action counter, which does not advance during idle
  periods and must not serve as a realtime clock.
- `grid`: immutable public terrain; player and guard spawn markers are removed.
- `guard_position`, `guard_facing` and `legal_actions`.
- `visible_cells` and `visible_player`, which is `None` outside guard sight.
- `sound`: a coarse audible player-noise cue or `None`.

True player state, collection state, the renderer and environment references
are excluded. `GameState` and `Scenario` remain privileged environment data.
The static floor plan, chest and exit locations are public to the guard.

The scheduler also supports optional policy hooks:

- `notice(observation)` on each fixed tick.
- `advance_time(seconds)` for policy timers.
- `pursuing=True` to retain the alerted movement interval after direct sight
  is lost. Direct sightings automatically trigger that interval.

Reset/recreate policy memory and its random generator on retry or a new maze.
Expose `GuardDebugData` separately for F2; debug targets, paths and belief
values are renderer outputs, not policy inputs. The renderer clips all world
and debug graphics to player sight.

## Current Demonstration Policy

`DemoPatrolGuard` uses seeded legal patrol moves, avoiding immediate reversal
when alternatives exist. On sighting a player, it chooses a legal neighbor
with the smallest Manhattan distance to the observed position. After sight is
lost, it retains the last seen cell for up to four seconds, or until reaching
it. It receives no hidden-position updates. Its local greedy rule can oscillate
near walls. `WaitingGuard` always waits and is used by controlled fixtures.

## Integrated AI Strategies

The entry point accepts `--guard reactive|rule|belief|demo`. The rule-based
guard is the default; the original demo remains explicitly selectable.
All three AI policies consume only GuardObservation;
the rule-based and probabilistic policies share A* navigation and four behavior
states. Belief tracking uses approximate movement transitions, direct sightings,
negative visual evidence and coarse sound weights. Reset recreates the policy.
See the [evaluation notes](../results/guard_evaluation_notes.md) for the
900-trial experiment, metrics and limitations.

## Perception and Feedback

### Vision and flashlight

Player awareness is the current cell plus all eight neighbors, including
wall-adjacent diagonals. Everything outside this ring is opaque and no map
memory is kept. Movement remains cardinal.

The guard flashlight covers a forward 90-degree cone with Euclidean radius
five. Supercover sight checks block walls and diagonal corner peeking. The
physical beam is visible where it enters the player's local floor; F1 adds
outlines. A direct sighting produces a red border/warning, fading over 0.9s
after sight is lost. Being seen is not instant capture.

### Player noise and guard footsteps

Player walk/run sounds remain at the emission cell for 0.65s. Silent actions
do not erase earlier active noise. Guard hearing follows traversable floor
paths. The latest audible event exposes dominant-axis bearing and a near
(path distance <=2) / far (>2) band, not source coordinates or exact distance.

Successful guard moves create footstep events independently of player actions.
Waiting/blocked moves emit none. Player hearing has radius six floor steps
and volume factor `(7-distance)/7`. Walls force detours or block transmission.
An event lasts 0.30s. `FootstepCue.turn` is a legacy field name for the unique,
monotonic footstep event ID; it is not a player-action count.

Playback occurs once per event, at most 40% channel volume, with east/west
panning. V mutes playback while preserving visual cues. Audio-device failure
also leaves visual cues available. Pauses stop playback without replaying an
old event on resume; reset/new maze clears sound state.

### Treasure light

Chest light spreads up to four traversable floor steps around the source.
Open corners transmit a weaker hint: off direct sight, intensity is multiplied
by 0.4. Sealed walls stop transmission. The cue gives direction and a tint on
already visible local floor; remote geometry and the chest marker stay hidden.
Collecting the chest extinguishes the cue. Player-facing cues are separate
from guard observations.

## Maps, Controls and Reset

Coordinates are `(x, y)` with an upper-left origin. `#` is a wall and `.` or
space is floor. Exactly one `P`, `G`, `A`, `E` defines the player, guard, chest
and exit. All markers are reachable. The default 21×15 maze randomizes walls,
turns, loops and placements, and checks objective routes around the initial
guard spawn. Fixed fixtures are stored in `maps/`.

Hold arrows/WASD to move; the most recently held direction wins. A fresh Shift
keypress toggles sneak/walk without repeated toggles on key repeat. Holding
Option/Alt temporarily enables running; releasing it restores the base mode.
Idle is not pause. R resets the same layout, policy and clock. M creates a fresh
maze at the same level number; N advances only after escape. Retry/new maze
clears held keys. See the README for the complete control table.

## Verification and Documentation

Run `python -m unittest discover -s tests -v` from the repository root using
the game environment. All 115 methods passed on macOS with no failures or skips;
see the [full verification record](../results/member-b-verification.txt).
The original record in
[results/member-a-verification.txt](../results/member-a-verification.txt)
contains 53 passing test methods. Core rule/scheduler checks use the standard
library; optional GUI/audio checks use Pygame with SDL dummy drivers.

`python -m src --headless` checks the legacy fixed training route: chest pickup
at player action 13 and escape at action 22, with a stationary guard. This is
an environment regression check, not a realtime or policy benchmark.

A seed reproduces maze geometry and the demonstration policy's RNG. Matching
realtime outcomes also requires the same timed inputs. Fixed simulation ticks
support repeatable timing checks independently of rendering update frequency.

- [Combined project report (Word)](CS664_Project_Xu_Chen.docx)
- [Project proposal (Word)](Project%20Simple%20Proposal.docx)
