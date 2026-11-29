import unittest
from game import (GameState, Tank, Base, Wall, Direction, Action)


def make_state(walls=(), t0=(6, 4), t1=(2, 4)):
    tanks = [Tank(t0[0], t0[1], Direction.UP, 0),
             Tank(t1[0], t1[1], Direction.DOWN, 1)]
    bases = [Base(8, 4, 0), Base(0, 4, 1)]
    return GameState(9, 9, tanks, bases, {p: Wall(*p) for p in walls})


def fire_cycle(s):
    return s.apply_action(Action.FIRE).apply_action(Action.STAY)


class TestGame(unittest.TestCase):
    def test_move_into_wall(self):
        s = make_state(walls=[(5, 4)]).apply_action(Action.MOVE_UP)
        self.assertEqual((s.tanks[0].row, s.tanks[0].col), (6, 4))

    def test_move_out_of_map(self):
        s = make_state(t0=(6, 8)).apply_action(Action.MOVE_RIGHT)
        self.assertEqual((s.tanks[0].row, s.tanks[0].col), (6, 8))

    def test_bullet_hits_wall(self):
        s = fire_cycle(make_state(walls=[(5, 4)]))
        self.assertEqual(s.walls[(5, 4)].hp, 2)

    def test_wall_destroyed(self):
        st = make_state(walls=[(5, 4)])
        st.walls[(5, 4)].hp = 1
        self.assertNotIn((5, 4), fire_cycle(st).walls)

    def test_bullet_hits_tank(self):
        s = fire_cycle(make_state(t1=(4, 4)))
        self.assertEqual(s.tanks[1].hp, 5)

    def test_bullet_hits_base(self):
        s = fire_cycle(make_state(t0=(3, 4), t1=(2, 6)))
        self.assertEqual(s.bases[1].hp, 8)

    def test_bullet_flies_without_hit(self):
        s = fire_cycle(make_state(t1=(2, 6)))
        self.assertEqual(len(s.bullets), 1)
        self.assertEqual(s.bullets[0].row, 3)

    def test_tank_zero_hp_loses(self):
        s = make_state(); s.tanks[1].hp = 0
        self.assertTrue(s.is_terminal()); self.assertEqual(s.winner(), 0)

    def test_base_zero_hp_loses(self):
        s = make_state(); s.bases[0].hp = 0
        self.assertTrue(s.is_terminal()); self.assertEqual(s.winner(), 1)

    def test_both_destroyed_is_draw(self):
        s = make_state(); s.tanks[0].hp = 0; s.tanks[1].hp = 0
        self.assertTrue(s.is_terminal())
        self.assertIsNone(s.winner()); self.assertEqual(s.utility(0), 0)

    def test_same_cycle_mutual_kill_is_draw(self):
        s = make_state(t0=(5, 4), t1=(3, 4))
        s.tanks[0].hp = 1; s.tanks[1].hp = 1
        s = s.apply_action(Action.FIRE).apply_action(Action.FIRE)
        self.assertIsNone(s.winner()); self.assertTrue(s.is_terminal())


if __name__ == "__main__":
    unittest.main()