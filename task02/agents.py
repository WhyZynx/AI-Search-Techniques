import time
from functools import lru_cache

from game import (Action, Base, Direction, MOVE_TO_DIRECTION, Tank, Wall,
                  create_default_state)


class SearchTimeout(Exception):
    pass


class Agent:
    def __init__(self, name, depth):
        if not isinstance(depth, int) or isinstance(depth, bool) or depth < 1:
            raise ValueError("depth must be a positive integer")
        self.name = name
        self.depth = depth              
        self.nodes_expanded = 0
        self.deadline = None
        self.completed_depth = 0
        self.total_nodes = 0

    def choose_action(self, state):
        raise NotImplementedError

    def iterative_deepening(self, state, time_budget):
        if time_budget <= 0:
            raise ValueError("time_budget must be positive")
        original_depth = self.depth
        deadline = time.perf_counter() + time_budget
        self.deadline = deadline
        self.total_nodes = 0
        best_action = state.get_legal_actions()[-1]
        self.completed_depth = 0
        try:
            for depth in range(1, original_depth + 1):
                self.depth = depth
                try:
                    action = self.choose_action(state)
                except SearchTimeout:
                    self.total_nodes += self.nodes_expanded
                    break
                self.total_nodes += self.nodes_expanded
                best_action = action
                self.completed_depth = depth
        finally:
            self.depth = original_depth
            self.deadline = None
        return best_action
    
    def terminal_value(self, state, me, depth):
        u = state.utility(me)
        if u > 0:
            return u + depth
        if u < 0:
            return u - depth
        return 0


class MinimaxAgent(Agent):
    def __init__(self, depth=3, name="Minimax"):
        super().__init__(name, depth)

    def evaluate(self, state, player):
        own_tank = state.tanks[player]
        other_tank = state.tanks[1 - player]
        own_base = state.bases[player]
        other_base = state.bases[1 - player]
        return (
            25 * (own_tank.hp - other_tank.hp)
            + 15 * (own_base.hp - other_base.hp)
        )

    def root_action_preference(self, state, action, child):
        """Resolve equal material-search values without arbitrary firing."""
        player = state.current_player
        preference = (
            _tactical_position_score(child, player)
            - _tactical_position_score(state, player)
        )

        if action == Action.FIRE:
            tank = state.tanks[player]
            target = first_hit(
                state, tank.row, tank.col, tank.direction,
                state.width + state.height,
            )
            enemy_tank = state.tanks[1 - player]
            enemy_base = state.bases[1 - player]
            if target is enemy_tank:
                preference += 30
            elif target is enemy_base:
                preference += 24
            elif (isinstance(target, Wall)
                  and wall_blocks_base(target, tank.row, tank.col,
                                       tank.direction, enemy_base)):
                preference += 14
            else:
                preference -= 24

        before = state.tanks[player]
        after = child.tanks[player]
        if action in MOVE_TO_DIRECTION and (before.row, before.col) == (
                after.row, after.col):
            preference -= 8
        return preference

    def choose_action(self, state):
        self.nodes_expanded = 0
        me = state.current_player
        best_action = None
        best_value = float("-inf")
        best_preference = float("-inf")
        for action, child in self._ordered_children(state, me):
            preference = self.root_action_preference(state, action, child)
            value = self._minimax(child, self.depth - 1, me)
            if (value > best_value
                    or (value == best_value and preference > best_preference)):
                best_value = value
                best_preference = preference
                best_action = action
        return best_action

    def _ordered_children(self, state, me):
        children = [
            (action, state.apply_action(action))
            for action in state.get_legal_actions()
        ]

        def value(child):
            if child.is_terminal():
                return child.utility(me)
            return self.evaluate(child, me)

        children.sort(
            key=lambda item: value(item[1]),
            reverse=state.current_player == me,
        )
        return children

    def _minimax(self, state, depth, me):
        self.nodes_expanded += 1
        if self.deadline is not None and time.perf_counter() > self.deadline:
            raise SearchTimeout
        if state.is_terminal():
            return self.terminal_value(state, me, depth) 
        if depth == 0:
            return self.evaluate(state, me)

        values = [
            self._minimax(child, depth - 1, me)
            for _, child in self._ordered_children(state, me)
        ]

        if state.current_player == me:
            return max(values)          
        return min(values)              
    
class AlphaBetaAgent(MinimaxAgent):
    def __init__(self, depth=3, name="Alpha-Beta"):
        super().__init__(depth, name)

    def choose_action(self, state):
        self.nodes_expanded = 0
        me = state.current_player
        best_action = None
        best_value = float("-inf")
        best_preference = float("-inf")
        for action, child in self._ordered_children(state, me):
            preference = self.root_action_preference(state, action, child)
            value = self._alphabeta(child, self.depth - 1,
                                    float("-inf"), float("inf"), me)
            if (value > best_value
                    or (value == best_value and preference > best_preference)):
                best_value = value
                best_preference = preference
                best_action = action
        return best_action

    def _alphabeta(self, state, depth, alpha, beta, me):
        self.nodes_expanded += 1
        if self.deadline is not None and time.perf_counter() > self.deadline:
            raise SearchTimeout
        if state.is_terminal():
            return self.terminal_value(state, me, depth)
        if depth == 0:
            return self.evaluate(state, me)

        if state.current_player == me:              
            value = float("-inf")
            for _, child in self._ordered_children(state, me):
                value = max(value, self._alphabeta(
                    child, depth - 1, alpha, beta, me))
                alpha = max(alpha, value)
                if alpha >= beta:
                    break                           
            return value
        else:                                       
            value = float("inf")
            for _, child in self._ordered_children(state, me):
                value = min(value, self._alphabeta(
                    child, depth - 1, alpha, beta, me))
                beta = min(beta, value)
                if alpha >= beta:
                    break                           
            return value


W_TANK_HP, W_BASE_HP = 150, 100
W_AIM_TANK, W_AIM_BASE = 28, 20
W_BULLET_TANK, W_BULLET_BASE = 150, 100
W_AIM_WALL, W_BULLET_WALL = 12, 14
W_APPROACH = 4
W_TANK_THREAT = 100


def first_hit(state, row, col, direction, max_steps):
    target, _ = first_hit_with_distance(
        state, row, col, direction, max_steps
    )
    return target


def first_hit_with_distance(state, row, col, direction, max_steps):
    for step in range(1, max_steps + 1):
        row += direction.drow
        col += direction.dcol
        if not state.in_bounds(row, col):
            return None, None
        if (row, col) in state.walls:
            return state.walls[(row, col)], step
        tank = state.tank_at(row, col)
        if tank is not None:
            return tank, step
        base = state.base_at(row, col)
        if base is not None:
            return base, step
    return None, None


@lru_cache(maxsize=128)
def _base_distance_field(width, height, base_position, wall_positions):
    walls = set(wall_positions)
    distances = {}
    queue = []
    base_row, base_col = base_position

    for direction in Direction:
        cell = (base_row + direction.drow, base_col + direction.dcol)
        row, col = cell
        if (0 <= row < height and 0 <= col < width
                and cell not in walls and cell not in distances):
            distances[cell] = 0
            queue.append(cell)

    cursor = 0
    while cursor < len(queue):
        row, col = queue[cursor]
        cursor += 1
        for direction in Direction:
            cell = (row + direction.drow, col + direction.dcol)
            next_row, next_col = cell
            if (0 <= next_row < height and 0 <= next_col < width
                    and cell not in walls and cell not in distances):
                distances[cell] = distances[(row, col)] + 1
                queue.append(cell)
    return distances


def distance_to_base(state, tank, base):
    distances = _base_distance_field(
        state.width, state.height, (base.row, base.col),
        tuple(sorted(state.walls)),
    )
    return distances.get((tank.row, tank.col))


def _tactical_position_score(state, player):
    """Small tie-break score for aiming, advancing, mobility and immediate risk."""
    tank = state.tanks[player]
    enemy_tank = state.tanks[1 - player]
    enemy_base = state.bases[1 - player]
    target = first_hit(state, tank.row, tank.col, tank.direction,
                       state.width + state.height)

    score = 0
    if target is enemy_tank:
        score += 30
    elif target is enemy_base:
        score += 24
    elif isinstance(target, Wall) and wall_blocks_base(
            target, tank.row, tank.col, tank.direction, enemy_base):
        score += 14

    # Prefer a shorter route to a useful firing position, without letting
    # this tie-break outweigh the material value searched by Minimax.
    distance = distance_to_base(state, tank, enemy_base)
    if distance is not None:
        score -= 2 * distance

    score += sum(
        not state.is_blocked(tank.row + direction.drow,
                             tank.col + direction.dcol)
        for direction in Direction
    )

    if first_hit(state, enemy_tank.row, enemy_tank.col,
                 enemy_tank.direction, state.width + state.height) is tank:
        score -= 30
    for bullet in state.bullets:
        if bullet.owner != player and first_hit(
                state, bullet.row, bullet.col, bullet.direction, 3) is tank:
            score -= 70
    return score


def wall_blocks_base(wall, row, col, direction, base):
    wall_row, wall_col = wall.row - row, wall.col - col
    base_row, base_col = base.row - wall.row, base.col - wall.col
    wall_steps = wall_row * direction.drow + wall_col * direction.dcol
    base_steps = base_row * direction.drow + base_col * direction.dcol
    wall_cross = wall_row * direction.dcol - wall_col * direction.drow
    base_cross = base_row * direction.dcol - base_col * direction.drow
    return wall_steps > 0 and base_steps > 0 and wall_cross == 0 and base_cross == 0


class HeuristicMixin:
    def evaluate(self, state, me):
        return (
            self._side_score(state, me)
            - self._side_score(state, 1 - me)
            + self._bullet_score(state, me)
            - self._bullet_score(state, 1 - me)
        )

    def root_action_preference(self, state, action, child):
        player = state.current_player
        own_before, own_after = state.tanks[player], child.tanks[player]
        preference = self.evaluate(child, player) - self.evaluate(state, player)
        if self._tank_threatened(child, player):
            preference -= 60

        if action in {
            Action.MOVE_UP, Action.MOVE_DOWN,
            Action.MOVE_LEFT, Action.MOVE_RIGHT,
        }:
            if ((own_before.row, own_before.col)
                    == (own_after.row, own_after.col)):
                preference -= 25

        if action == Action.FIRE:
            tank = state.tanks[player]
            enemy_tank = state.tanks[1 - player]
            enemy_base = state.bases[1 - player]
            target = first_hit(
                state, tank.row, tank.col, tank.direction,
                max(state.width, state.height)
            )
            if target is enemy_tank:
                preference += 30
            elif target is enemy_base:
                preference += 22
            elif isinstance(target, Wall) and wall_blocks_base(
                target, tank.row, tank.col, tank.direction, enemy_base
            ):
                preference += 16
            elif target is None or target in (tank, state.bases[player]):
                preference -= 12
            else:
                preference -= 8
        return preference

    @staticmethod
    def _tank_threatened(state, player):
        tank = state.tanks[player]
        for bullet in state.bullets:
            if (bullet.owner != player
                    and first_hit(state, bullet.row, bullet.col,
                                  bullet.direction, 3) is tank):
                return True
        enemy = state.tanks[1 - player]
        return first_hit(
            state, enemy.row, enemy.col, enemy.direction,
            max(state.width, state.height)
        ) is tank

    def _side_score(self, state, p):
        tank, base = state.tanks[p], state.bases[p]
        enemy_tank, enemy_base = state.tanks[1 - p], state.bases[1 - p]

        score = W_TANK_HP * tank.hp + W_BASE_HP * base.hp

        target = first_hit(state, tank.row, tank.col, tank.direction,
                           max(state.width, state.height))
        if target is enemy_tank:
            score += W_AIM_TANK
        elif target is enemy_base:
            score += W_AIM_BASE
        elif target is tank:
            score -= W_AIM_TANK
        elif target is base:
            score -= W_AIM_BASE
        elif isinstance(target, Wall) and wall_blocks_base(
            target, tank.row, tank.col, tank.direction, enemy_base
        ):
            score += W_AIM_WALL * (4 - target.hp)

        enemy_aim = first_hit(
            state, enemy_tank.row, enemy_tank.col,
            enemy_tank.direction, max(state.width, state.height)
        )
        if enemy_aim is tank:
            score -= W_TANK_THREAT
        elif enemy_aim is base:
            score -= W_AIM_BASE

        mobility = sum(
            not state.is_blocked(tank.row + direction.drow,
                                 tank.col + direction.dcol)
            for direction in Direction
        )
        score += mobility * 2

        distance = distance_to_base(state, tank, enemy_base)
        if distance is None:
            score -= W_APPROACH * (state.width + state.height)
        else:
            score += W_APPROACH * (state.width + state.height - distance)
        return score

    def _bullet_score(self, state, player):
        score = 0

        for bullet in state.bullets:
            target, distance = first_hit_with_distance(
                state, bullet.row, bullet.col, bullet.direction,
                state.width + state.height,
            )
            if target is None:
                continue
            cycles_to_hit = (distance + 2) // 3
            urgency = 1 / (1 + 0.5 * (cycles_to_hit - 1))

            shooter = bullet.owner
            shooter_sign = 1 if shooter == player else -1
            if isinstance(target, Tank):
                damage_value = W_BULLET_TANK * (1.5 if target.hp == 1 else 1)
                impact_sign = 1 if target.owner != shooter else -1
                score += shooter_sign * impact_sign * damage_value * urgency
            elif isinstance(target, Base):
                damage_value = W_BULLET_BASE
                impact_sign = 1 if target.owner != shooter else -1
                score += shooter_sign * impact_sign * damage_value * urgency
            elif isinstance(target, Wall):
                shooter_target_base = state.bases[1 - shooter]
                if wall_blocks_base(
                    target, bullet.row, bullet.col,
                    bullet.direction, shooter_target_base
                ):
                    score += (shooter_sign * W_BULLET_WALL
                              * (4 - target.hp) * urgency)
            else:
                continue

        return score


class HeuristicMinimaxAgent(HeuristicMixin, MinimaxAgent):
    def __init__(self, depth=3):
        super().__init__(depth, name="Heuristic Minimax")


class HeuristicAlphaBetaAgent(HeuristicMixin, AlphaBetaAgent):
    def __init__(self, depth=3):
        super().__init__(depth, name="Heuristic Alpha-Beta")
        
import importlib.util
import inspect

AGENT_REGISTRY = {}


def register_agent(name, cls):
    if not callable(getattr(cls, "choose_action", None)):
        raise TypeError(f"{cls.__name__} must define choose_action(state)")
    AGENT_REGISTRY[name] = cls


def load_external_agents(path):
    spec = importlib.util.spec_from_file_location("ext_agent_module", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name, cls in inspect.getmembers(module, inspect.isclass):
        if cls.__module__ == module.__name__ and callable(getattr(cls, "choose_action", None)):
            register_agent(name, cls)


for _n, _c in [("Minimax", MinimaxAgent), ("Alpha-Beta", AlphaBetaAgent),
               ("Heuristic Minimax", HeuristicMinimaxAgent),
               ("Heuristic Alpha-Beta", HeuristicAlphaBetaAgent)]:
    register_agent(_n, _c)


if __name__ == "__main__":
    s = create_default_state()
    s.tanks[1].row = 5
    s.tanks[1].col = 4
    s.tanks[1].hp = 1
    s.walls[(5, 3)] = Wall(5, 3)
    s.walls[(5, 5)] = Wall(5, 5)

    agent = MinimaxAgent(depth=2)
    print(agent.choose_action(s))
    print(agent.nodes_expanded)

    for d in range(1, 5):
        agent = MinimaxAgent(depth=d)
        start = time.perf_counter()
        action = agent.choose_action(create_default_state())
        elapsed = time.perf_counter() - start
        print(d, action, agent.nodes_expanded, round(elapsed, 4))
