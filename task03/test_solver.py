import unittest

from kakuro_model import KakuroModel
from solver.backtracking import solve


ASSIGNMENT_PUZZLE = [
    ["#", "#", {"down": 44}, {"down": 16}, {"down": 9}, "#",
     {"down": 15}, {"down": 44}, "#"],
    ["#", {"right": 22}, ".", ".", ".",
     {"right": 3, "down": 11}, ".", ".", {"down": 14}],
    ["#", {"right": 28, "down": 17}, ".", ".", ".", ".", ".", ".", "."],
    [{"right": 14}, ".", ".", "#", {"right": 20, "down": 12},
     ".", ".", ".", "."],
    [{"right": 17}, ".", ".", {"right": 22, "down": 29},
     ".", ".", ".", ".", {"down": 7}],
    ["#", {"right": 28, "down": 12}, ".", ".", ".", ".",
     {"right": 12}, ".", "."],
    [{"right": 14}, ".", ".", ".", ".", {"down": 7},
     {"right": 6, "down": 12}, ".", "."],
    [{"right": 39}, ".", ".", ".", ".", ".", ".", ".", "#"],
    ["#", {"right": 16}, ".", ".", {"right": 8}, ".", ".", ".", "#"],
]

EXAMPLE_PUZZLE = [
    ["#", "#", {"down": 21}, {"down": 14}, "#"],
    ["#", {"right": 12, "down": 14}, ".", ".", {"down": 11}],
    [{"right": 21}, ".", ".", ".", "."],
    [{"right": 11}, ".", ".", ".", "."],
    ["#", {"right": 16}, ".", ".", "#"],
]


class TestKakuroSolver(unittest.TestCase):
    def test_solves_assignment_puzzle_and_records_propagation(self):
        model = KakuroModel(ASSIGNMENT_PUZZLE)
        solution, trace = solve(model, return_trace=True)

        self.assertEqual(len(model.variables), 48)
        self.assertEqual(len(model.constraints), 28)
        self.assertTrue(model.is_solution_valid(solution))
        self.assertTrue(any(event["type"] == "propagation" for event in trace))
        self.assertEqual(trace[-1]["type"], "solution")

    def test_solves_provided_5x5_example(self):
        model = KakuroModel(EXAMPLE_PUZZLE)
        solution = solve(model)

        self.assertEqual(len(model.variables), 12)
        self.assertEqual(len(model.constraints), 8)
        self.assertTrue(model.is_solution_valid(solution))

    def test_backtracking_handles_a_run_that_propagation_cannot_finish(self):
        model = KakuroModel([[{"right": 3}, ".", "."]])

        solution, trace = solve(model, return_trace=True)

        self.assertTrue(model.is_solution_valid(solution))
        self.assertTrue(any(event["type"] == "try" for event in trace))

    def test_rejects_an_impossible_run(self):
        model = KakuroModel([[{"right": 18}, ".", "."]])

        self.assertIsNone(solve(model))


if __name__ == "__main__":
    unittest.main()
