from dataclasses import dataclass, replace
from enum import Enum

WIN_SCORE = 100_000


class Action(Enum):
    MOVE_UP = 0
    MOVE_DOWN = 1
    MOVE_LEFT = 2
    MOVE_RIGHT = 3
    FIRE = 4
    STAY = 5


class Direction(Enum):
    UP = (-1, 0)
    DOWN = (1, 0)
    LEFT = (0, -1)
    RIGHT = (0, 1)

    @property
    def drow(self):
        return self.value[0]

    @property
    def dcol(self):
        return self.value[1]


MOVE_TO_DIRECTION = {
    Action.MOVE_UP: Direction.UP,
    Action.MOVE_DOWN: Direction.DOWN,
    Action.MOVE_LEFT: Direction.LEFT,
    Action.MOVE_RIGHT: Direction.RIGHT,
}


@dataclass
class Tank:
    row: int
    col: int
    direction: Direction
    owner: int
    hp: int = 6

    def is_alive(self):
        return self.hp > 0


@dataclass
class Wall:
    row: int
    col: int
    hp: int = 3


@dataclass
class Base:
    row: int
    col: int
    owner: int
    hp: int = 9

    def is_alive(self):
        return self.hp > 0


@dataclass
class Bullet:
    row: int
    col: int
    direction: Direction
    owner: int


class GameState:
    def __init__(self, width, height, tanks, bases, walls,
                 bullets=None, current_player=0):
        self.width = width
        self.height = height
        self.tanks = tanks
        self.bases = bases
        self.walls = walls
        self.bullets = bullets if bullets is not None else []
        self.current_player = current_player
        self.last_bullet_paths = []

    def copy(self):
        return GameState(
            self.width,
            self.height,
            [replace(t) for t in self.tanks],
            [replace(b) for b in self.bases],
            {pos: replace(w) for pos, w in self.walls.items()},
            [replace(b) for b in self.bullets],
            self.current_player,
        )

    def in_bounds(self, row, col):
        return 0 <= row < self.height and 0 <= col < self.width

    def tank_at(self, row, col):
        for t in self.tanks:
            if t.is_alive() and t.row == row and t.col == col:
                return t
        return None

    def base_at(self, row, col):
        for b in self.bases:
            if b.is_alive() and b.row == row and b.col == col:
                return b
        return None

    def is_blocked(self, row, col):
        return (not self.in_bounds(row, col)
                or (row, col) in self.walls
                or self.tank_at(row, col) is not None
                or self.base_at(row, col) is not None)

    def __str__(self):
        grid = [[".." for _ in range(self.width)] for _ in range(self.height)]
        for (r, c) in self.walls:
            grid[r][c] = "##"
        for b in self.bases:
            if b.is_alive():
                grid[b.row][b.col] = f"B{b.owner}"
        for t in self.tanks:
            if t.is_alive():
                grid[t.row][t.col] = f"T{t.owner}"
        for bl in self.bullets:
            if self.in_bounds(bl.row, bl.col):
                grid[bl.row][bl.col] = "**"
        return "\n".join(" ".join(row) for row in grid)

    def get_legal_actions(self):
        return [Action.FIRE, Action.MOVE_UP, Action.MOVE_DOWN,
                Action.MOVE_LEFT, Action.MOVE_RIGHT, Action.STAY]

    def apply_cycle(self, actions):
        """Apply both players' actions from the same pre-cycle state."""
        if isinstance(actions, dict):
            actions = [actions.get(player, Action.STAY) for player in (0, 1)]
        if len(actions) != 2 or any(action not in self.get_legal_actions()
                                    for action in actions):
            raise ValueError("actions must contain one legal action per player")

        new_state = self.copy()
        origins = [(tank.row, tank.col) for tank in new_state.tanks]
        destinations = list(origins)

        for player, action in enumerate(actions):
            tank = new_state.tanks[player]
            if not tank.is_alive():
                continue
            if action == Action.FIRE:
                new_state.bullets.append(
                    Bullet(tank.row, tank.col, tank.direction, player)
                )
            elif action in MOVE_TO_DIRECTION:
                direction = MOVE_TO_DIRECTION[action]
                tank.direction = direction
                row = tank.row + direction.drow
                col = tank.col + direction.dcol
                if (new_state.in_bounds(row, col)
                        and (row, col) not in new_state.walls
                        and new_state.base_at(row, col) is None):
                    destinations[player] = (row, col)

        alive = [tank.is_alive() for tank in new_state.tanks]
        if alive == [True, True]:
            if (destinations[0] == destinations[1]
                    and destinations[0] != origins[0]):
                destinations = list(origins)
            elif (destinations[0] == origins[1]
                  and destinations[1] == origins[0]):
                destinations = list(origins)
            else:
                for player in (0, 1):
                    other = 1 - player
                    if (destinations[player] == origins[other]
                            and destinations[other] == origins[other]):
                        destinations[player] = origins[player]

        for tank, (row, col) in zip(new_state.tanks, destinations):
            tank.row, tank.col = row, col

        paths = new_state._resolve_bullet_tank_collisions()
        if new_state.is_terminal():
            new_state.bullets = []
            new_state.last_bullet_paths = paths
        else:
            new_state._move_bullets(paths)
        return new_state

    def apply_action(self, action):
        """Advance one alternating action for adversarial-search trees."""
        new_state = self.copy()
        existing_bullets = list(new_state.bullets)
        collision_paths = new_state._resolve_bullet_tank_collisions(
            existing_bullets
        )
        if not new_state.is_terminal():
            new_state._do_action(action)
            if action in MOVE_TO_DIRECTION:
                collision_paths.extend(
                    new_state._resolve_bullet_tank_collisions(
                        existing_bullets
                    )
                )

        if new_state.is_terminal():
            new_state.bullets = []
            new_state.last_bullet_paths = collision_paths
        elif self.current_player == 1:
            new_state._move_bullets(collision_paths)
        else:
            new_state.last_bullet_paths = collision_paths
        new_state.current_player = 1 - self.current_player
        return new_state

    def _do_action(self, action):
        tank = self.tanks[self.current_player]
        if not tank.is_alive():
            return

        if action == Action.STAY:
            return

        if action == Action.FIRE:
            self.bullets.append(
                Bullet(tank.row, tank.col, tank.direction, tank.owner))
            return

        direction = MOVE_TO_DIRECTION[action]
        tank.direction = direction
        new_row = tank.row + direction.drow
        new_col = tank.col + direction.dcol
        if not self.is_blocked(new_row, new_col):
            tank.row = new_row
            tank.col = new_col

    def _bullet_target(self, row, col):
        if not self.in_bounds(row, col):
            return "out"

        if (row, col) in self.walls:
            return ("wall", (row, col))

        tank = self.tank_at(row, col)
        if tank is not None:
            return ("tank", tank.owner)

        base = self.base_at(row, col)
        if base is not None:
            return ("base", base.owner)

        return None

    def _resolve_bullet_tank_collisions(self, candidates=None):
        candidates = list(self.bullets if candidates is None else candidates)
        active_ids = {id(bullet) for bullet in self.bullets}
        hit_ids = set()
        damage = {}
        paths = []

        for bullet in candidates:
            if id(bullet) not in active_ids:
                continue
            tank = self.tank_at(bullet.row, bullet.col)
            if tank is None or tank.owner == bullet.owner:
                continue
            hit_ids.add(id(bullet))
            damage[tank.owner] = damage.get(tank.owner, 0) + 1
            paths.append({
                "start": (bullet.row, bullet.col),
                "path": [(bullet.row, bullet.col)],
                "owner": bullet.owner,
                "direction": bullet.direction,
                "survived": False,
                "hit": True,
                "impact": {
                    "row": bullet.row,
                    "col": bullet.col,
                    "type": "tank",
                },
            })

        if not hit_ids:
            return paths
        for owner, amount in damage.items():
            self.tanks[owner].hp -= amount
        self.bullets = [b for b in self.bullets if id(b) not in hit_ids]
        return paths

    def _move_bullets(self, prior_paths=None):
        paths = list(prior_paths or [])
        records = [{
            "bullet": bullet,
            "start": (bullet.row, bullet.col),
            "path": [],
            "hit": False,
            "impact": None,
        } for bullet in self.bullets]

        for _ in range(3):
            damage = {}
            for record in records:
                if record["hit"]:
                    continue

                bullet = record["bullet"]
                bullet.row += bullet.direction.drow
                bullet.col += bullet.direction.dcol
                record["path"].append((bullet.row, bullet.col))

                target = self._bullet_target(bullet.row, bullet.col)
                if target is None:
                    continue

                record["hit"] = True
                if target == "out":
                    record["impact"] = {
                        "row": bullet.row,
                        "col": bullet.col,
                        "type": "boundary",
                    }
                else:
                    damage[target] = damage.get(target, 0) + 1
                    record["impact"] = {
                        "row": bullet.row,
                        "col": bullet.col,
                        "type": target[0],
                    }

            for (kind, key), amount in damage.items():
                if kind == "wall":
                    wall = self.walls.get(key)
                    if wall is not None:
                        wall.hp -= amount
                        if wall.hp <= 0:
                            del self.walls[key]
                elif kind == "tank":
                    self.tanks[key].hp -= amount
                elif kind == "base":
                    self.bases[key].hp -= amount

            if self.is_terminal():
                break

        self.bullets = [
            record["bullet"] for record in records if not record["hit"]
        ] if not self.is_terminal() else []
        paths.extend({
            "start": record["start"],
            "path": record["path"],
            "owner": record["bullet"].owner,
            "direction": record["bullet"].direction,
            "survived": not record["hit"],
            "hit": record["hit"],
            "impact": record["impact"],
        } for record in records if record["path"])
        self.last_bullet_paths = paths
        
    def _is_defeated(self, player):
        return (not self.tanks[player].is_alive()
                or not self.bases[player].is_alive())

    def is_terminal(self):
        return self._is_defeated(0) or self._is_defeated(1)

    def winner(self):
        defeated0 = self._is_defeated(0)
        defeated1 = self._is_defeated(1)
        if defeated0 and not defeated1:
            return 1
        if defeated1 and not defeated0:
            return 0
        return None

    def utility(self, player):
        w = self.winner()
        if w is None:
            return 0
        return WIN_SCORE if w == player else -WIN_SCORE


def create_default_state():
    tanks = [
        Tank(row=8, col=3, direction=Direction.UP, owner=0),
        Tank(row=2, col=7, direction=Direction.DOWN, owner=1),
    ]
    bases = [
        Base(row=10, col=5, owner=0),
        Base(row=0, col=5, owner=1),
    ]
    wall_positions = [
        (0, 1), (0, 4),
        (1, 1), (1, 4), (1, 8),
        (2, 1), (2, 6), (2, 10),
        (4, 2), (4, 4), (4, 5),
        (5, 0), (5, 1), (5, 2), (5, 6), (5, 7), (5, 8),
        (6, 3), (6, 4),
        (7, 1), (7, 6), (7, 7), (7, 9),
        (8, 4), (8, 9),
        (9, 0), (9, 5), (9, 7), (9, 9),
        (10, 0), (10, 2), (10, 9), (10, 10),
    ]
    walls = {pos: Wall(pos[0], pos[1]) for pos in wall_positions}
    return GameState(11, 11, tanks, bases, walls)


if __name__ == "__main__":
    s = create_default_state()
    print(s.is_terminal(), s.winner())

    s.tanks[1].hp = 1
    t = s.apply_action(Action.FIRE).apply_action(Action.STAY)
    print(t.is_terminal())
    t = t.apply_action(Action.STAY).apply_action(Action.STAY)
    print(t.is_terminal(), t.winner(), t.utility(0), t.utility(1))

    d = create_default_state()
    d.tanks[0].hp = 0
    d.tanks[1].hp = 0
    print(d.is_terminal(), d.winner(), d.utility(0))
