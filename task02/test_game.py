import unittest
from agents import (AlphaBetaAgent, HeuristicAlphaBetaAgent,
                    HeuristicMinimaxAgent, MinimaxAgent, first_hit)
from game import (Action, Base, Bullet, Direction, GameState, Tank, Wall)
from game import create_default_state
from experiments import RandomAgent


def make_state(walls=(), t0=(6, 4), t1=(2, 4)):
    tanks = [Tank(t0[0], t0[1], Direction.UP, 0),
             Tank(t1[0], t1[1], Direction.DOWN, 1)]
    bases = [Base(8, 4, 0), Base(0, 4, 1)]
    return GameState(9, 9, tanks, bases, {p: Wall(*p) for p in walls})


def fire_cycle(s):
    return s.apply_action(Action.FIRE).apply_action(Action.STAY)


class TestGame(unittest.TestCase):
    def test_random_agent_initializes_and_returns_legal_action(self):
        state = create_default_state()

        self.assertIn(RandomAgent(seed=0).choose_action(state),
                      state.get_legal_actions())

    def test_alpha_beta_matches_minimax_and_prunes_nodes(self):
        state = create_default_state()
        pairs = [
            (MinimaxAgent(3), AlphaBetaAgent(3)),
            (HeuristicMinimaxAgent(3), HeuristicAlphaBetaAgent(3)),
        ]
        for minimax, alpha_beta in pairs:
            with self.subTest(agent=minimax.name):
                self.assertEqual(minimax.choose_action(state),
                                 alpha_beta.choose_action(state))
                self.assertLess(alpha_beta.nodes_expanded,
                                minimax.nodes_expanded)

    def test_heuristic_takes_a_different_route_after_approaching_center(self):
        state = create_default_state()
        for action in (Action.MOVE_UP, Action.MOVE_RIGHT,
                       Action.MOVE_RIGHT, Action.MOVE_UP):
            state = state.apply_cycle([action, Action.STAY])

        self.assertEqual(MinimaxAgent(4).choose_action(state), Action.MOVE_UP)
        self.assertEqual(HeuristicMinimaxAgent(4).choose_action(state),
                         Action.FIRE)

    def test_minimax_does_not_fire_into_an_empty_lane_on_a_tie(self):
        state = create_default_state()
        state.tanks[0].direction = Direction.LEFT
        state.walls[(6, 3)] = Wall(6, 3)

        self.assertEqual(MinimaxAgent(depth=1).choose_action(state),
                         Action.MOVE_UP)
        self.assertEqual(AlphaBetaAgent(depth=1).choose_action(state),
                         Action.MOVE_UP)

    def test_minimax_fires_when_facing_an_enemy_in_a_clear_lane(self):
        state = make_state(t0=(5, 4))

        self.assertEqual(MinimaxAgent(depth=1).choose_action(state),
                         Action.FIRE)

    def test_heuristic_tracks_bullets_more_than_three_cells_away(self):
        state = make_state(t0=(6, 3), t1=(2, 6))
        state.bullets = [Bullet(3, 4, Direction.DOWN, owner=1)]
        agent = HeuristicAlphaBetaAgent(depth=1)

        target = first_hit(state, 3, 4, Direction.DOWN, 9)

        self.assertIs(target, state.bases[0])
        self.assertLess(agent._bullet_score(state, 0), 0)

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

    def test_destroyed_wall_does_not_block_later_bullet_in_same_cycle(self):
        state = make_state(walls=[(5, 4)])
        state.walls[(5, 4)].hp = 1
        state.bullets = [
            Bullet(6, 4, Direction.UP, 0),
            Bullet(5, 2, Direction.RIGHT, 1),
        ]

        state._move_bullets()

        self.assertNotIn((5, 4), state.walls)
        self.assertIn((5, 4), state.last_bullet_paths[1]["path"])
        self.assertTrue(state.last_bullet_paths[1]["survived"])

    def test_bullet_hits_tank(self):
        s = fire_cycle(make_state(t1=(4, 4)))
        self.assertEqual(s.tanks[1].hp, 5)

    def test_tank_moving_into_bullet_cell_is_hit_before_bullet_advances(self):
        state = make_state()
        state.bullets = [Bullet(5, 4, Direction.DOWN, owner=1)]

        next_state = state.apply_action(Action.MOVE_UP)

        self.assertEqual(next_state.tanks[0].hp, 5)
        self.assertEqual(next_state.bullets, [])
        self.assertEqual(next_state.last_bullet_paths[0]["impact"]["type"],
                         "tank")

    def test_bullet_hits_base(self):
        s = fire_cycle(make_state(t0=(3, 4), t1=(2, 6)))
        self.assertEqual(s.bases[1].hp, 8)

    def test_bullet_flies_three_cells_without_hit(self):
        s = fire_cycle(make_state(t1=(2, 6)))
        self.assertEqual(len(s.bullets), 1)
        self.assertEqual((s.bullets[0].row, s.bullets[0].col), (3, 4))

    def test_bullet_continues_next_cycle_until_collision_or_boundary(self):
        state = make_state(t0=(6, 0), t1=(2, 6))
        state.bullets = [Bullet(6, 0, Direction.UP, owner=0)]

        state._move_bullets()
        self.assertEqual((state.bullets[0].row, state.bullets[0].col), (3, 0))
        state._move_bullets()
        self.assertEqual((state.bullets[0].row, state.bullets[0].col), (0, 0))
        state._move_bullets()
        self.assertEqual(state.bullets, [])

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

    def test_heuristic_agent_dodges_incoming_bullet(self):
        state = create_default_state()
        state.bullets.append(Bullet(5, 4, Direction.DOWN, owner=1))
        agent = HeuristicAlphaBetaAgent(depth=4)

        action = agent.choose_action(state)
        next_state = state.apply_action(action)

        self.assertIn(action, {
            Action.MOVE_UP, Action.MOVE_DOWN,
            Action.MOVE_LEFT, Action.MOVE_RIGHT,
        })
        bullet = next_state.bullets[0]
        self.assertIsNot(
            first_hit(next_state, bullet.row, bullet.col,
                      bullet.direction, 3),
            next_state.tanks[0],
        )


if __name__ == "__main__":
    unittest.main()
