# CS664_TermProject
A Python museum stealth game featuring intelligent guards, A* pathfinding, and probabilistic player tracking.
# CS664_TermProject
A Python museum stealth game featuring intelligent guards, A* pathfinding, and probabilistic player tracking.

## Project scope

We plan to build a turn-based 2D museum stealth game in Python. The player collects an artifact and escapes while a guard searches using limited vision and sound observations. The initial scope is one player, one guard, and a small grid map. The guard must never read the player's hidden position directly.

## Team responsibilities

The roles below define the proposed two-person split. Member A and Member B are role labels; individual names will be assigned by the team.

| Area | Member A — Game environment and perception | Member B — Guard AI and evaluation |
| --- | --- | --- |
| Core implementation | Map loading, player movement, collisions, artifact collection, escape and capture rules, and turn execution | A* navigation, guard state machine, probabilistic player-location tracking, and action selection |
| Perception and decisions | Generate legal visual and sound observations, including wall occlusion | Consume observations to patrol, chase, investigate, and search |
| Visualization | Pygame interface, controls, map rendering, and debug overlays | Supply guard state, target, planned path, and belief data for the overlays |
| Testing | Movement, terminal rules, vision, sound, and observation boundaries | Pathfinding, belief normalization, state transitions, and guard policies |
| Evaluation | Create test maps and help validate automated player scenarios | Implement baseline comparisons, batch experiments, metrics, and charts |
| Documentation | Draft environment, sensing, interface, and gameplay sections | Draft algorithms, belief model, experimental design, and results sections |

### File ownership

The following is the planned structure; these modules have not yet been implemented.

```text
src/
├── contracts.py        # Shared: observation, action, and debug-data formats
├── environment.py      # A: true state, game rules, and turn execution
├── sensors.py          # A: vision and sound observations
├── renderer.py         # A: Pygame display and overlays
├── pathfinding.py      # B: A* navigation
├── belief_tracker.py   # B: player-location probability updates
└── guard_policy.py     # B: guard states and decisions
maps/                   # A leads; both review
tests/                  # Each member tests their modules; both test integration
experiments/            # B leads; A helps validate scenarios
results/                # Generated experiment outputs
```

### Shared responsibilities

- Agree on game rules, turn order, capture timing, and interfaces before implementing separate modules.
- Review each other's core code and verify that the guard cannot access hidden player information.
- Integrate regularly, reproduce failures, and run the relevant tests after merging.
- Define automated player policies together and compare three guards under the same sensing and movement rules: random patrol with chase on sight, rule-based investigation, and probabilistic search.
- Jointly interpret results, document limitations, and ensure report claims match saved outputs.
- Prepare the final report, project ZIP, setup instructions, and approximately ten-minute recorded demonstration. Both members should explain their contribution and understand the complete system.

## Parallel development workflow

1. **Agree on the contract.** Define observation fields, legal actions, return values, and the exact turn sequence in `contracts.py`. Observations may include the map, guard state, visible cells, the player position only when visible, and permitted sound evidence. Debug-only true state must remain separate from policy inputs.
2. **Develop independently.** Member A uses a temporary guard that always waits. Member B uses small maps and simulated observations to test AI without the interface.
3. **Integrate the smallest working loop early.** Make one player action and one guard action work together before adding belief updates and visualization.
4. **Use separate branches.** For example, `feature/environment` and `feature/guard-ai`. Keep changes focused, review pull requests, and notify the other member before changing shared interfaces.
5. **Add features incrementally.** Complete the playable baseline first, then probabilistic tracking, then batch experiments and presentation polish.

### Planned integration boundary

```python
observation = environment.observe_guard()
action = guard.choose_action(observation)
environment.step_guard(action)
```

This snippet illustrates the proposed guard-side interface, not a complete game loop. Player actions and terminal checks are handled by the environment according to the agreed turn order. Guard visualization data should be exposed separately from the chosen action.
