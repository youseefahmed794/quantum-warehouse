"""Deterministic allocation-contract regression tests; no QPU or external calls."""
import itertools
import random
import unittest

from quantum_warehouse import greedy, loads


class AllocationContractTest(unittest.TestCase):
    def test_out_of_range_or_non_integer_assignment_rejected(self):
        for invalid in [-1, 4, 5, True, False, 1.0, "10", None]:
            with self.subTest(mask=invalid):
                with self.assertRaisesRegex(ValueError, "mask"):
                    loads([[2, 9], [7, 3]], invalid)

    def test_unequal_cost_rows_rejected(self):
        for costs in ([[2, 9], [7]], [[2], [7, 3]], [[], []], [[1, 2]], [{0: 1, 1: 2}, [1, 2]], [{1, 2}, [1, 2]], None):
            with self.subTest(costs=costs):
                with self.assertRaises(ValueError):
                    loads(costs, 0)
                with self.assertRaises(ValueError):
                    greedy(costs)

    def test_invalid_costs_rejected(self):
        for invalid in [-1, float("nan"), float("inf"), -float("inf"), True, "1", None]:
            with self.subTest(cost=invalid):
                with self.assertRaisesRegex(ValueError, "finite non-negative"):
                    loads([[1, invalid], [2, 4]], 2)
                with self.assertRaisesRegex(ValueError, "finite non-negative"):
                    greedy([[1, invalid], [2, 4]])

    def test_all_jobs_counted_against_scalar_reference(self):
        rng = random.Random(20261230)
        checked = 0
        for n in range(1, 9):
            for _ in range(8):
                costs = [[rng.randrange(30) for _ in range(n)] for _ in range(2)]
                exact = None
                for assignment in itertools.product((0, 1), repeat=n):
                    mask = sum(robot << i for i, robot in enumerate(assignment))
                    expected = tuple(sum(costs[robot][j] for j, r in enumerate(assignment)
                                         if r == robot) for robot in range(2))
                    actual = loads(costs, mask)
                    self.assertEqual(actual, expected)
                    exact = max(actual) if exact is None else min(exact, max(actual))
                    checked += 1
                greedy_mask = greedy(costs)
                self.assertTrue(0 <= greedy_mask < 2 ** n)
                self.assertGreaterEqual(max(loads(costs, greedy_mask)), exact)
        self.assertEqual(checked, 4080)

    def test_valid_fractional_and_zero_costs(self):
        self.assertEqual(loads(((0, 2.5), (1.5, 3)), 1), (2.5, 1.5))
        self.assertEqual(loads(((0, 2.5), (1.5, 3)), 0), (2.5, 0))
        self.assertEqual(greedy(((0, 2.5), (1.5, 3))), 1)


if __name__ == "__main__":
    unittest.main()
