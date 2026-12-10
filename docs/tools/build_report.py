"""Build the editable course report from verified local evidence.

Run using a Python environment with python-docx. The optional --notes-tool path
points to the document skill's insert_note.py for native Word footnotes.
No project game files or original proposal are modified.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / 'docs'
OUTPUT = DOCS / 'CS664_Project_Xu_Annabella.docx'
ASSETS = DOCS / 'report-assets'

CONTENT = r'''
# Museum Heist with an Intelligent Guard
CS664 Term Project
Annabella Xu and Xi Chen
December 9, 2026

## 1. Project Overview
We implemented a realtime Python museum stealth game in which a player collects a treasure chest and escapes while avoiding a guard. The environment combines restricted player visibility, directional guard vision, acoustic clues, procedural maze generation and independent actor movement. Guard decisions receive visual and acoustic observations rather than the player's hidden position.

The implementation separates game state, sensing, action selection and presentation. A moving demonstration guard supports interactive play and integration testing. The verification suite records 53 passing test methods covering environment rules, sensing, map generation, controls, rendering, audio events and realtime scheduling. [[FN1]]

## 2. Project Scope and Course Connection
The game contains one player, one guard, walls, one treasure chest and one exit. The project uses Python and Pygame for simulation and visualization. It represents a stealth task in which observations are restricted and an agent must act without direct access to hidden player information. [[FN2]]

The realtime design makes movement speed, approaching footsteps and flashlight avoidance observable while the player is stationary. The world remains a discrete grid, allowing legal movement, contact and sensing to be checked consistently. Walls define impassable boundaries and shape both visual and acoustic information.

The project connects the course's emphasis on Python implementation and verification to agent design and spatial reasoning. Separating the environment from the policy makes it possible to examine decisions under a common set of sensing and movement rules. [[FN3]]

## 3. Gameplay and realtime rules
Each level contains one player, one guard, one treasure chest and one exit. Entering the chest cell collects it automatically. Entering the exit while carrying the chest immediately wins the level. Reaching the exit before collection does not win. Capture occurs when player and guard occupy the same cell; being seen produces an alert and pursuit, not instant capture. Capture is checked before pickup or escape whenever an atomic move is resolved. [[FN4]]

Movement is cardinal. The player sees the current cell and all eight neighbors, including diagonals, but cannot move diagonally. All other cells and entity markers remain opaque, including previously visited terrain. This full 3x3 proximity awareness is intentionally different from the guard's occluded forward vision. No exploration map is maintained.

| Actor or mode | Nominal time per cell | Acoustic behavior |
| --- | --- | --- |
| Player sneaking | 0.42 seconds | Silent |
| Player walking | 0.25 seconds | Noise radius 4 floor steps |
| Player running | 0.16 seconds | Noise radius 7 floor steps |
| Guard patrolling | 0.32 seconds | A footstep after a successful move |
| Guard alerted or pursuing | 0.21 seconds | Faster sequence of moving footsteps |

Running changes the frequency of one-cell moves; it does not jump two cells. A player cannot run through a guard, wall or intermediate objective. A blocked attempt consumes its movement cooldown without emitting noise. Remaining idle is silent, but the guard continues moving. Intervals are rounded to the fixed simulation ticks, so these are nominal timing parameters rather than exact measured animation speeds.

Hold the arrow keys or WASD to move. Press Shift to toggle sneak/walk. Hold Option (Alt on a Mac keyboard) together with a direction to run temporarily; releasing it restores the selected base mode. P pauses, H opens paused help, and V mutes audio. R retries the same layout; M generates a fresh maze at the current level number. After escape, N starts a new randomized level. Loss of window focus pauses the simulation and clears held keys.

## 4. Architecture and information boundaries
The code separates authoritative true state, restricted observations, guard decisions, and presentation. This is essential because the guard is allowed to know the static floor plan but must not receive the player's current hidden position. GameState and Scenario remain privileged environment data. Immutable observation objects are the intended policy boundary, although ordinary Python objects are not a security sandbox against hostile code. [[FN5]]

| Module | Main responsibility |
| --- | --- |
| contracts.py and environment.py | Data contracts, true state, legal movement, objectives and contact |
| realtime.py | Fixed-step timing and independent actor cooldowns |
| sensors.py | Player proximity view, guard vision, sound and chest-light cues |
| maze.py | Seeded maze geometry and reachable randomized placements |
| renderer.py and audio.py | Pygame display, fog, flashlight, warnings and synthesized footfalls |
| demo_guard.py and stub_guard.py | Replaceable moving and stationary integration fixtures |

### 4.1 Independent scheduling
RealtimeGame accumulates rendering-frame time and resolves simulation in 1/60-second ticks. Player input and guard actions have independent cooldowns. If both actors are due in one tick, the player moves and terminal conditions are checked first, followed by guard observation/action and another terminal check. The scheduler stops on capture or escape. It caps a single rendering-frame delta at 0.25 seconds to prevent a long application stall from producing a large catch-up sequence. Pauses do not accumulate simulation time. [[FN6]]

This design supports a moving guard while the player is idle and permits timing tests independent of the graphical frame rate. Repeated outcomes require the same timed inputs as well as the same random seed. A seed alone reproduces the map and demonstration RNG, not a human play session.

### 4.2 Policy interface
The integration point remains choose_action(observation), returning a legal cardinal action or wait. GuardObservation contains simulation_time, the static grid, guard position/facing, visible cells, the visible player position or None, a coarse sound cue or None, and legal actions. The legacy field turn counts player actions and must not be used as a realtime clock. Debug targets, paths and belief values are exposed separately to the renderer.

The GUI uses Environment.move_player and move_guard through RealtimeGame. Older step/step_player/step_guard methods remain for legacy deterministic fixtures. Their turn-based behavior is not the interactive game's timing model. Resetting a level recreates the scheduler, policy memory and RNG, and clears sound and held inputs.

## 5. Implemented sensing and player feedback
### 5.1 Guard flashlight and detection
The guard's flashlight provides a forward 90-degree cone with Euclidean radius five cells. A supercover line-of-sight check rejects walls and diagonal corner peeking. Only walkable visible cells enter the guard observation. The player position is included only while it is in that visible set. A physical flashlight tint is visible wherever the beam enters the player's nearby floor, even when the guard sprite is still outside the player's ring. The beam does not uncover distant rooms. [[FN7]]

A direct sighting produces a red screen border and a warning. The border fades over 0.9 seconds after line of sight is lost. Figure 1 shows a controlled scene with the player in the flashlight cone, illustrating the detection warning and restricted map visibility.

[IMAGE:spotted-warning.png:5.55]
Figure 1. Controlled sighting scene. The red border indicates detection; the guard itself is outside the player's visible ring. The screenshot was generated from the current implementation.

### 5.2 Sound for the guard and player
Player footsteps use shortest traversable floor paths rather than straight-line distance. Walking has acoustic radius four and running radius seven. A successful noisy step leaves an event at its actual emission cell for 0.65 seconds. A later silent movement does not relocate or immediately erase that event. The guard receives the latest audible event as a coarse cardinal bearing and near/far band; near means path distance at most two. Neither the source coordinates nor its exact distance is disclosed.

A successful guard move produces a separate footstep event with a unique identifier, even if the player has made no move. Player hearing has radius six floor steps. The volume factor is (7 - d) / 7 for audible path distance d, with a maximum playback channel volume of 40 percent. East/west source bearing affects stereo panning. Events expire after 0.30 seconds and are played once rather than on every rendered frame. Waiting and blocked guard moves produce no footstep. Muting or a missing sound device leaves the visual direction and loudness cues available.

### 5.3 Treasure light and walls
The chest emits a faint warm hint spreading up to four cardinal floor-path steps in all directions. The hint can reach around an open corner; off direct line of sight its intensity is multiplied by 0.4. Sealed walls prevent transmission. Strength increases as path distance decreases and is capped at 0.35. Only already visible local floor is tinted, so the cue suggests proximity without exposing remote terrain or the chest marker. Collection extinguishes the light.

Walls therefore have three consistent roles: they block movement, occlude flashlight sight, and change the paths available to light and sound. A longer route can put a source outside its sensing radius. The nearby-light and acoustic models are deliberate gameplay simplifications, not physical simulations.

## 6. Procedural maps and demonstration guard
The default map is a seeded 21 by 15 maze. Randomized depth-first corridor carving creates connected passages, and additional wall openings create loops. Player, guard, chest and exit positions are randomized and distinct. Generation checks reachability and requires routes from player to chest and chest to exit that remain open if the initial guard cell is treated as occupied. This prevents an initially stationary guard from sealing every objective route, but does not guarantee victory against a moving policy. There are no separate block objects or traps. Fixed training, gallery and corridor maps remain available for controlled checks. [[FN8]]

DemoPatrolGuard provides the current interactive opponent. It chooses seeded legal patrol moves while avoiding immediate reversal when alternatives exist. On a sighting, it selects a legal neighbor with minimum Manhattan distance to the observed player. After sight loss, it retains only the last seen cell for up to four seconds, or until reaching it. This local greedy navigation rule can oscillate or become ineffective near walls.

## 7. Testing and Verification
The recorded verification suite contains 53 passing test methods. Map-generation checks include 100 standard maze seeds and 20 small-maze seeds as subcases within those methods. The table summarizes the tested behaviors. [[FN9]]

| Test module | Methods | Main evidence |
| --- | --- | --- |
| test_environment.py | 26 | Rules, contact, phase fixtures, reset, visibility and restricted observations |
| test_detection_and_maze.py | 8 | Acoustic cutoff, light attenuation, seeded maps and spawn reachability |
| test_gui.py | 8 | Keyboard modifiers, pause/focus, audio events, fog, flashlight and warning rendering |
| test_realtime.py | 11 | Idle guard movement, actor rates, frame-rate independence, expiring cues and terminal timing |
| Total | 53 | All passed in the saved verification record |

Realtime timing checks compare simulation states under 120, 60 and 20 rendering updates per second for the same tested inputs. Other checks cover pause without catch-up, capped stalls, rejection of invalid time deltas, immediate pickup/escape, and prevention of running through occupied cells. GUI/audio checks use SDL dummy drivers where appropriate.

The legacy command python -m src --headless follows a fixed training route with an always-waiting guard. Its saved output shows chest collection at player action 13 and escape at action 22. This reproducible regression fixture exercises the environment rules separately from the realtime scheduler.

## 8. Guard AI Algorithms
### 8.1 A* Navigation
[BLANK]

### 8.2 Guard Behavior State Machine
[BLANK]

### 8.3 Probabilistic Player Tracking
[BLANK]

## 9. Comparative Evaluation
### 9.1 Experimental Design
[BLANK]

### 9.2 Results and Analysis
[BLANK]

## 10. Limitations and Team Contributions
The implementation uses deterministic sensing and a simplified light-diffusion model. The full neighboring player ring includes diagonals beside walls, whereas the guard flashlight uses stricter occlusion. Running has no stamina cost, and higher level numbers do not automatically increase difficulty. The demonstration guard uses local greedy navigation. Maps are checked for connectivity and accessible objective routes.

Realtime outcomes depend on timed inputs as well as the random seed. Reproducible simulation checks use the same fixed-step inputs. The frame-stall cap limits catch-up after a delay, so simulation time is distinct from wall-clock time. Legacy turn-based regression fixtures exercise the underlying rules separately from the interactive realtime scheduler.

| Team Member | Contribution |
| --- | --- |
| Annabella Xu | Game environment, rules, perception, controls, renderer and audio, map fixtures, integration checks and project documentation |
| Xi Chen | |

## Appendix A. Setup and Running Instructions
Use Python 3.10 or later and install pygame==2.6.1. The game environment used for the current local checks is macOS with Python 3.12 and Pygame 2.6.1. Core scheduler/rule checks use the standard library; GUI/audio checks additionally require Pygame. From the repository root on macOS:

```
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m src
python -m unittest discover -s tests -v
```

Use python -m src --seed 664 to reproduce a maze layout. Use python -m src --map maps/training.txt --waiting-guard to load a fixed training fixture.

'''

NOTES = {
    1: 'CS664_TermProject, results/member-a-verification.txt and src/ implementation, reviewed December 9, 2026.',
    2: 'Annabella Xu and Xi Chen, "Project Proposal: Museum Heist with an Intelligent Guard," original proposal, docs/Project Simple Proposal.docx, reviewed December 9, 2026.',
    3: 'Suresh Kalathur, CS664 Term Project: Broad Guidelines (2026), 1. Course document supplied locally as metcs664_TermProject.pdf.',
    4: 'CS664_TermProject, src/environment.py, src/contracts.py and src/__main__.py, local feature/environment working tree, reviewed December 9, 2026.',
    5: 'CS664_TermProject, src/contracts.py, src/environment.py and docs/member-a-handoff.md, reviewed December 9, 2026.',
    6: 'CS664_TermProject, src/realtime.py and tests/test_realtime.py, reviewed December 9, 2026.',
    7: 'CS664_TermProject, src/sensors.py, src/renderer.py and src/audio.py, reviewed December 9, 2026. Figure 1 is a controlled rendering generated from those local modules.',
    8: 'CS664_TermProject, src/maze.py and src/demo_guard.py, reviewed December 9, 2026.',
    9: 'CS664_TermProject, results/member-a-verification.txt and tests/test_environment.py, test_detection_and_maze.py, test_gui.py and test_realtime.py, reviewed December 9, 2026.'
}


def style_font(style, size, bold=False):
    style.font.name = 'Times New Roman'
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.color.rgb = RGBColor(0, 0, 0)
    fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for key in list(fonts.attrib):
        if 'Theme' in key:
            del fonts.attrib[key]
    for key in ('ascii', 'hAnsi', 'eastAsia', 'cs'):
        fonts.set(qn('w:' + key), 'Times New Roman')


def add_text(p, text):
    for part in re.split(r'(\[\[FN\d+\]\])', text):
        if part:
            p.add_run(part)


def table(doc, lines):
    rows = [[cell.strip() for cell in line.strip().strip('|').split('|')] for line in lines]
    rows.pop(1)
    count = len(rows[0])
    if any(len(row) != count for row in rows):
        raise ValueError('Unequal table column count: ' + repr(rows))
    t = doc.add_table(rows=0, cols=count)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    widths = [2.3, 4.2] if count == 2 else [2.35, 0.85, 3.3]
    if count == 3 and 'Nominal' in rows[0][1]:
        widths = [2.0, 1.5, 3.0]
    elif count == 3 and 'Intended' in rows[0][1]:
        widths = [1.9, 3.4, 1.2]
    for row_index, values in enumerate(rows):
        cells = t.add_row().cells
        trpr = cells[0]._tc.getparent().get_or_add_trPr()
        cant = OxmlElement('w:cantSplit')
        trpr.append(cant)
        if row_index == 0:
            repeat = OxmlElement('w:tblHeader')
            trpr.append(repeat)
        for col, (cell, value) in enumerate(zip(cells, values)):
            cell.width = Inches(widths[col])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
            pr = cell._tc.get_or_add_tcPr()
            margins = OxmlElement('w:tcMar')
            for name in ('top', 'bottom', 'left', 'right'):
                v = OxmlElement('w:' + name)
                v.set(qn('w:w'), '80')
                v.set(qn('w:type'), 'dxa')
                margins.append(v)
            pr.append(margins)
            borders = OxmlElement('w:tcBorders')
            for edge in ('top', 'bottom', 'left', 'right'):
                v = OxmlElement('w:' + edge)
                v.set(qn('w:val'), 'single')
                v.set(qn('w:sz'), '4')
                v.set(qn('w:color'), 'D9D9D9')
                borders.append(v)
            pr.append(borders)
            if row_index == 0:
                shade = OxmlElement('w:shd')
                shade.set(qn('w:fill'), 'EDEDED')
                pr.append(shade)
            p = cell.paragraphs[0]
            if rows[0][col] == 'Methods':
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.0
            if row_index == 0:
                p.paragraph_format.keep_with_next = True
            for run in [p.add_run(value)]:
                run.font.name = 'Times New Roman'
                run.font.size = Pt(11)
                run.bold = row_index == 0
    for col, width in zip(t.columns, widths):
        col.width = Inches(width)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def build(notes_tool):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.top_margin = sec.bottom_margin = sec.left_margin = sec.right_margin = Inches(1)
    sec.header_distance = sec.footer_distance = Inches(0.45)
    for name in ('Normal', 'Body Text', 'Title', 'Subtitle', 'Heading 1', 'Heading 2', 'Caption', 'Header', 'Footer'):
        style_font(doc.styles[name], 12)
    normal = doc.styles['Normal'].paragraph_format
    normal.line_spacing = 1.1
    normal.space_after = Pt(6)
    normal.widow_control = True
    style_font(doc.styles['Title'], 18, True)
    style_font(doc.styles['Heading 1'], 15, True)
    style_font(doc.styles['Heading 2'], 13, True)
    style_font(doc.styles['Caption'], 10)
    style_font(doc.styles['Header'], 9)
    style_font(doc.styles['Footer'], 10)
    for name in ('Heading 1', 'Heading 2'):
        fmt = doc.styles[name].paragraph_format
        fmt.keep_with_next = True
        fmt.space_before, fmt.space_after = Pt(12), Pt(6)
    for name, size in (('Footnote Text', 10), ('Footnote Reference', 10), ('Report Code', 10)):
        if name not in doc.styles:
            doc.styles.add_style(name, WD_STYLE_TYPE.CHARACTER if name.endswith('Reference') else WD_STYLE_TYPE.PARAGRAPH)
        style_font(doc.styles[name], size)
    doc.styles['Footnote Reference'].font.superscript = True
    doc.styles['Footnote Text'].paragraph_format.space_after = Pt(2)
    doc.styles['Footnote Text'].paragraph_format.line_spacing = 1.0
    for border in doc.styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):
        border.set(qn('w:val'), 'nil')
    header = sec.header.paragraphs[0]
    header.text = 'CS664 Term Project'
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer = sec.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field = OxmlElement('w:fldSimple')
    field.set(qn('w:instr'), 'PAGE')
    footer._p.append(field)
    doc.core_properties.title = 'Museum Heist with an Intelligent Guard'
    doc.core_properties.subject = 'CS664 project report'
    doc.core_properties.author = 'Annabella Xu and Xi Chen'
    doc.core_properties.keywords = 'CS664, realtime, environment, project report'
    # A heading and its following paragraph must be separate native blocks.
    source = re.sub(r'(?m)^(#{2,3} [^\n]+)\n(?!\n)', r'\1\n\n', CONTENT.strip())
    blocks = source.replace(' [[FN', '[[FN').split('\n\n')
    for block in blocks:
        if not block.strip():
            continue
        if block.startswith('# '):
            lines = block.splitlines()
            doc.add_paragraph(lines[0][2:], 'Title')
            for line in lines[1:]:
                p = doc.add_paragraph(line)
                p.paragraph_format.space_after = Pt(3)
            continue
        if block.startswith('## '):
            p = doc.add_paragraph(block[3:], 'Heading 1')
            p.paragraph_format.keep_with_next = True
            if block.startswith('## 5.'):
                p.paragraph_format.page_break_before = True
        elif block.startswith('### '):
            p = doc.add_paragraph(block[4:], 'Heading 2')
            p.paragraph_format.keep_with_next = True
        elif block.strip() == '[BLANK]':
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(12)
        elif block.startswith('|'):
            table(doc, block.splitlines())
        elif block.startswith('```'):
            p = doc.add_paragraph('\n'.join(block.splitlines()[1:-1]), 'Report Code')
            p.paragraph_format.keep_together = True
        elif block.startswith('[IMAGE:'):
            # The caption may share the same paragraph block as the image marker.
            lines = block.splitlines()
            match = re.fullmatch(r'\[IMAGE:([^:]+):([\d.]+)\]', lines[0])
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
            p.add_run().add_picture(str(ASSETS / match[1]), width=Inches(float(match[2])))
            for caption in lines[1:]:
                doc.add_paragraph(caption, 'Caption')
        else:
            p = doc.add_paragraph()
            add_text(p, block.replace('\n', ' '))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='cs664-report-') as tmp:
        current = Path(tmp) / 'base.docx'
        doc.save(current)
        for number, note in NOTES.items():
            target = Path(tmp) / f'notes-{number}.docx'
            subprocess.run([sys.executable, str(notes_tool), str(current), '--kind', 'footnote',
                            '--marker', f'[[FN{number}]]', '--text', note, '--out', str(target)], check=True,
                           capture_output=True, text=True)
            current = target
        OUTPUT.write_bytes(current.read_bytes())
    paths = sorted((ROOT / 'src').glob('*.py')) + sorted((ROOT / 'tests').glob('*.py'))
    paths += [ROOT / 'results/member-a-verification.txt', ROOT / 'requirements.txt',
              DOCS / 'Project Simple Proposal.docx', DOCS / 'member-a-handoff.md']
    paths += [ASSETS / 'spotted-warning.png']
    manifest = {'as_of': '2026-12-09', 'snapshot': 'local feature/environment working tree',
                'report': OUTPUT.name,
                'files': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
    (ASSETS / 'report-evidence.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(OUTPUT)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--notes-tool', type=Path, required=True,
                        help='Path to documents skill scripts/insert_note.py')
    build(parser.parse_args().notes_tool)
