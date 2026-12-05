# AI Search Techniques — Final Project

Ton Duc Thang University · Faculty of Information Technology

Course: Introduction to Artificial Intelligence

This repository implements the three programming tasks in the final project: N-Queens (SAT and local search), Tank Battle (adversarial search), and Kakuro (CSP). The report and demo video are submission deliverables and are not included here.

## Requirements and setup

- Python 3 and pip
- Packages in `requirements.txt`
- A graphical desktop session for the PyGame interfaces

Create a virtual environment, activate it, and install the dependencies:

### macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Windows PowerShell

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

The project uses pygame-ce, which provides the `pygame` module used by the game. Use `deactivate` to leave the environment.

## Task 1 — N-Queens

### Glucose3 / SAT

The CNF generator assigns one Boolean variable to each square. Exactly one queen is required in every row and column; pairwise negative clauses forbid queens on a shared diagonal. The program uses PySAT's Glucose3 solver.

```bash
cd task01
python main.py
```

Choose `1` to solve a board and enter `N`. Choose `2` to run repeated experiments. The default range is `N=4` through `N=10`; the experiment reports variable and clause counts, CNF generation time, solver time, SAT status, and solution validation, then writes `sat_results.csv` in the current directory.

### Min-Conflicts

From the repository root:

```bash
python -m task01.min_conflicts_experiment
```

This compares random selection of a conflicted column with the `most_conflicts` selection heuristic. It reports success rate, average repair steps, and average runtime for each board size.

## Task 2 — Tank Battle

### Play the graphical game

Run from the repository root:

```bash
python task02/tank_ui.py
```

Select an algorithm for each player, then use **Next Move** or **Auto Play**. Bullets move cell by cell, up to three cells per cycle, and continue in later cycles until they hit an entity or leave the board. Use the left/right arrow keys to step backward/forward through the match; `Q` / `E` change the selected player’s algorithm, `N` makes a move, `P` toggles automatic play, `R` resets, and `L` loads an external agent. The game uses built-in placeholder sprites if image assets are unavailable.

An external agent must expose a class with `choose_action(state)` that returns one of the `Action` values from `task02/game.py`. You can also pass one or more Python agent files on launch:

```bash
python task02/tank_ui.py /path/to/agent.py
```

### Run game rules checks and search experiments

```bash
python -m unittest discover -s task02 -p 'test_*.py'
cd task02
python experiments.py
```

The experiment compares Minimax, Alpha-Beta, Heuristic Minimax, and Heuristic Alpha-Beta on shared scenarios. It reports search time, explored nodes, agreement with the corresponding Minimax action, and iterative-deepening depth under a time budget. CSV outputs and environment details are written under `task02/results/`.

## Task 3 — Kakuro CSP

The model represents every white square as a variable with domain `{1, ..., 9}`. Each across/down run has a target sum and an all-different constraint. The solver combines constraint propagation, MRV with degree tie-breaking, least-constraining-value ordering, and backtracking. The included UI contains the more complex 9×9 puzzle from the assignment and displays domains, propagation, choices, and backtracking events.

```bash
python task03/ui/kakuro_ui.py
```

Click **Solve**, toggle **Domains** to display candidate values, and use **Next** / **Previous** or the left/right arrow keys to inspect the recorded search trace. Click a white cell to inspect its current domain.

The model and solver can also be used independently by passing a grid to `KakuroModel` and calling `solve(model)` from `task03.solver.backtracking`.

## Submission checklist

The assignment asks each group member to submit a ZIP containing the named project folder, source subfolders, `README.md`, `requirements.txt`, `report.pdf`, and `demo.txt` with the demo URL. Preserve notebook cell outputs if notebooks are added. Check the course instructions for the exact group/student folder name and deadline.
