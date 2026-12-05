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
    # Giá trị là (drow, dcol): độ thay đổi hàng và cột khi đi 1 ô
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
    owner: int          # 0 hoặc 1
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
    owner: int          # đạn của ai bắn


class GameState:
    def __init__(self, width, height, tanks, bases, walls,
                 bullets=None, current_player=0):
        self.width = width
        self.height = height
        self.tanks = tanks              # list 2 Tank, chỉ số = owner
        self.bases = bases              # list 2 Base, chỉ số = owner
        self.walls = walls              # dict {(row, col): Wall}
        self.bullets = bullets if bullets is not None else []
        self.current_player = current_player   # ai đang đến lượt (0 hoặc 1)
        self.last_bullet_paths = []     # dữ liệu hiệu ứng đạn bay cho UI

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
        # Ô mà tank KHÔNG thể đi vào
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
        # FIRE đứng đầu để Alpha-Beta xét nhánh tốt trước
        return [Action.FIRE, Action.MOVE_UP, Action.MOVE_DOWN,
                Action.MOVE_LEFT, Action.MOVE_RIGHT, Action.STAY]

    def apply_action(self, action):
        new_state = self.copy()
        existing_bullets = list(new_state.bullets)
        collision_paths = new_state._resolve_bullet_tank_collisions(
            existing_bullets
        )
        if not new_state.is_terminal():
            new_state._do_action(action)
            # A tank can move into a bullet's current cell before the next
            # bullet phase. Resolve that collision now so it cannot slip
            # through the tank when bullets advance later in the cycle.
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
        # Thực hiện hành động của người chơi đang đến lượt (sửa trực tiếp state này)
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
        tank.direction = direction          # luôn quay theo hướng muốn đi
        new_row = tank.row + direction.drow
        new_col = tank.col + direction.dcol
        if not self.is_blocked(new_row, new_col):
            tank.row = new_row
            tank.col = new_col

    def _bullet_target(self, row, col):
        """Xác định đối tượng mà viên đạn va chạm."""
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
        """Resolve bullets already occupying a tank's cell."""
        candidates = list(self.bullets if candidates is None else candidates)
        active_ids = {id(bullet) for bullet in self.bullets}
        hit_ids = set()
        damage = {}
        paths = []

        for bullet in candidates:
            if id(bullet) not in active_ids:
                continue
            tank = self.tank_at(bullet.row, bullet.col)
            # A newly fired bullet is created on the firing tank's cell; it
            # leaves that cell during the next bullet phase and cannot hit
            # its shooter at launch.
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
        """Advance all bullets cell by cell, resolving each cycle step together."""
        paths = list(prior_paths or [])
        records = [{
            "bullet": bullet,
            "start": (bullet.row, bullet.col),
            "path": [],
            "hit": False,
            "impact": None,
        } for bullet in self.bullets]

        # All bullets advance one cell, then collisions and damage resolve
        # before any bullet advances to the next cell in this game cycle.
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

            # The round ends immediately after this cell step if an entity
            # has been destroyed. Hits in the same step resolve together.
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
        # Người chơi thua nếu tank HOẶC base của mình bị phá
        return (not self.tanks[player].is_alive()
                or not self.bases[player].is_alive())

    def is_terminal(self):
        return self._is_defeated(0) or self._is_defeated(1)

    def winner(self):
        # 0 hoặc 1 nếu có người thắng, None nếu chưa kết thúc hoặc hòa
        defeated0 = self._is_defeated(0)
        defeated1 = self._is_defeated(1)
        if defeated0 and not defeated1:
            return 1
        if defeated1 and not defeated0:
            return 0
        return None

    def utility(self, player):
        # Giá trị của trạng thái cuối từ góc nhìn của `player`
        w = self.winner()
        if w is None:
            return 0                        # hòa
        return WIN_SCORE if w == player else -WIN_SCORE


def create_default_state():
    # Bản đồ 9x9. Người chơi 0 ở dưới, người chơi 1 ở trên.
    tanks = [
        Tank(row=6, col=4, direction=Direction.UP, owner=0),
        Tank(row=2, col=4, direction=Direction.DOWN, owner=1),
    ]
    bases = [
        Base(row=8, col=4, owner=0),
        Base(row=0, col=4, owner=1),
    ]
    wall_positions = [(7, 3), (7, 4), (7, 5),
                      (1, 3), (1, 4), (1, 5),
                      (4, 2), (4, 3), (4, 5), (4, 6)]
    walls = {pos: Wall(pos[0], pos[1]) for pos in wall_positions}
    return GameState(9, 9, tanks, bases, walls)


if __name__ == "__main__":
    s = create_default_state()
    print(s.is_terminal(), s.winner())

    # Cho tank 1 còn 1 máu rồi bắn trúng
    s.tanks[1].hp = 1
    t = s.apply_action(Action.FIRE).apply_action(Action.STAY)
    print(t.is_terminal())
    t = t.apply_action(Action.STAY).apply_action(Action.STAY)
    print(t.is_terminal(), t.winner(), t.utility(0), t.utility(1))

    # Cả hai tank cùng bị phá: hòa
    d = create_default_state()
    d.tanks[0].hp = 0
    d.tanks[1].hp = 0
    print(d.is_terminal(), d.winner(), d.utility(0))
