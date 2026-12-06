import random
import time

from game import create_default_state
from engine import GameEngine
from agents import (Agent, MinimaxAgent, AlphaBetaAgent,
                    HeuristicMinimaxAgent, HeuristicAlphaBetaAgent)

import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CONFIGS = [MinimaxAgent, AlphaBetaAgent,
           HeuristicMinimaxAgent, HeuristicAlphaBetaAgent]

import csv, os, platform, sys

RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")


def init_csv(name, header):
    os.makedirs(RESULTS_DIR, exist_ok=True)
    with open(os.path.join(RESULTS_DIR, name), "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerow(header)


def append_rows(name, rows):
    with open(os.path.join(RESULTS_DIR, name), "a", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows(rows)


def save_environment():
    os.makedirs(RESULTS_DIR, exist_ok=True)
    with open(os.path.join(RESULTS_DIR, "environment.txt"), "w", encoding="utf-8") as f:
        f.write(f"OS: {platform.platform()}\nCPU: {platform.processor()}\n"
                f"Python: {sys.version}\n")


def make_scenarios(n=10, seed=0):
    rng = random.Random(seed)
    scenarios = [create_default_state()]
    while len(scenarios) < n:
        s = create_default_state()
        for _ in range(rng.choice([2, 4, 6, 8, 10])):
            if s.is_terminal():
                break
            actions = [rng.choice(s.get_legal_actions()) for _ in (0, 1)]
            s = s.apply_cycle(actions)
        if not s.is_terminal():
            scenarios.append(s)
    return scenarios


def benchmark(depths=(1, 2, 3, 4), n_scenarios=10):
    scenarios = make_scenarios(n_scenarios)
    init_csv("benchmark_results.csv",
             ["algorithm", "depth", "scenario", "time_s", "nodes", "action"])
    print(f"{'Depth':<6}{'Config':<22}{'Avg nodes':>12}{'Avg time(s)':>14}{'Same action as Minimax':>26}")
    for depth in depths:
        base_actions = {}
        for cls in CONFIGS:
            agent = cls(depth)
            nodes, total_time, actions, rows = 0, 0.0, [], []
            for i, s in enumerate(scenarios):
                start = time.perf_counter()
                action = agent.choose_action(s)
                elapsed = time.perf_counter() - start
                actions.append(action)
                total_time += elapsed
                nodes += agent.nodes_expanded
                rows.append([agent.name, depth, i, f"{elapsed:.6f}",
                             agent.nodes_expanded, action.name])
            append_rows("benchmark_results.csv", rows)
            key = "H" if cls in (HeuristicMinimaxAgent, HeuristicAlphaBetaAgent) else "P"
            if cls in (MinimaxAgent, HeuristicMinimaxAgent):
                base_actions[key] = actions
                same = "-"
            else:
                same = f"{sum(a == b for a, b in zip(actions, base_actions[key]))}/{len(actions)}"
            print(f"{depth:<6}{agent.name:<22}{nodes / len(scenarios):>12.0f}"
                  f"{total_time / len(scenarios):>14.4f}{same:>26}")
        print()

def play_match(agent0, agent1, max_cycles=60):
    engine = GameEngine(create_default_state())
    agents = [agent0, agent1]
    for cycle in range(1, max_cycles + 1):
        state = engine.state
        actions = []
        for player, agent in enumerate(agents):
            player_view = state.copy()
            player_view.current_player = player
            actions.append(agent.choose_action(player_view))
        state = engine.step(actions)
        if state.is_terminal():
            return state.winner(), cycle
    return None, max_cycles


def head_to_head(depth=3):
    print(f"Head-to-head (depth={depth}, each pair switches sides twice)")
    for i, a_cls in enumerate(CONFIGS):
        for b_cls in CONFIGS[i + 1:]:
            a_wins = b_wins = draws = 0
            for a_side in (0, 1):
                a, b = a_cls(depth), b_cls(depth)
                players = (a, b) if a_side == 0 else (b, a)
                winner, _ = play_match(*players)
                if winner is None:
                    draws += 1
                elif winner == a_side:
                    a_wins += 1
                else:
                    b_wins += 1
            print(f"{a_cls(depth).name:<22} vs {b_cls(depth).name:<22} "
                  f"{a_wins}-{b_wins} ({draws} draws)")

class RandomAgent(Agent):
    def __init__(self, seed=0):
        super().__init__("Random", 1)
        self.rng = random.Random(seed)

    def choose_action(self, state):
        return self.rng.choice(state.get_legal_actions())


def vs_random(depth=4, games=10):
    print(f"Versus Random (depth={depth}, {games} games per side)")
    for cls in CONFIGS:
        w = d = l = cycles = 0
        for g in range(games):
            for side in (0, 1):
                players = [None, None]
                players[side] = cls(depth)
                players[1 - side] = RandomAgent(g)
                winner, c = play_match(*players)
                cycles += c
                if winner == side:
                    w += 1
                elif winner is None:
                    d += 1
                else:
                    l += 1
        print(f"{cls(depth).name:<22} W{w} D{d} L{l}  avg cycles {cycles / (2 * games):.1f}")


def depth_in_budget(budget=0.05, n_scenarios=10):
    scenarios = make_scenarios(n_scenarios)
    init_csv("depth_results.csv", ["algorithm", "scenario", "budget_s",
             "max_depth_completed", "time_s", "nodes", "action"])
    print(f"Depth reached within {budget}s/move:")
    for cls in CONFIGS:
        agent, rows, depths = cls(10), [], []
        for i, s in enumerate(scenarios):
            start = time.perf_counter()
            action = agent.iterative_deepening(s, budget)
            elapsed = time.perf_counter() - start
            depths.append(agent.completed_depth)
            rows.append([agent.name, i, budget, agent.completed_depth,
                         f"{elapsed:.6f}", agent.total_nodes, action.name])
        append_rows("depth_results.csv", rows)
        print(f"{agent.name:<22}{sum(depths) / len(depths):.1f}")

if __name__ == "__main__":
    benchmark()
    depth_in_budget()
    vs_random()
    head_to_head(depth=4)
