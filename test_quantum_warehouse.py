import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from quantum_warehouse import distribution, evaluate, load_costs, loads

HERE = Path(__file__).resolve().parent


class WarehouseTest(unittest.TestCase):
    def test_obstacle_aware_bfs_and_handling(self):
        ids, costs = load_costs(["A#1", "...", "B.."])
        self.assertEqual(ids, ["1"])
        self.assertEqual(costs, [[9], [9]])

    def test_unreachable_and_duplicate_inputs(self):
        for bad in (["A#1#B"], ["A11B"], ["A.", "1B."]):
            with self.assertRaises(ValueError):
                load_costs(bad)

    def test_layout_type_contract(self):
        # A single string or a list of character arrays silently used to be
        # interpreted as a different map than the documented JSON schema.
        malformed = ("AB1", [["A", "B", "1"]], {"A": ".", "B": ".", "1": "."},
                     None, [], [""], ["AB1", None], ["AB1", 42], 42, True)
        for layout in malformed:
            with self.subTest(layout=layout):
                with self.assertRaises(ValueError):
                    load_costs(layout)
        self.assertEqual(load_costs(("AB1",)), load_costs(["AB1"]))

    def test_cli_rejects_duplicate_scenario_keys_and_malformed_rows(self):
        invalid = [
            ('{"same":["AB1"],"same":["A1B"]}', "duplicate JSON key"),
            ('{"characters":[["A","B","1"]]}', "row strings"),
            ('{"not_a_map":"AB1"}', "row strings"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i, (raw, expected) in enumerate(invalid):
                with self.subTest(raw=raw):
                    scenario = root / f"bad-{i}.json"
                    output = root / f"out-{i}"
                    scenario.write_text(raw, encoding="utf-8")
                    result = subprocess.run(
                        [sys.executable, str(HERE / "quantum_warehouse.py"),
                         "--scenarios", str(scenario), "--out", str(output),
                         "--shots", "1", "--seeds", "1", "--grid", "2"],
                        capture_output=True, text=True)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn(expected, result.stderr)
                    self.assertFalse(output.exists())

    def test_assignment_bits_and_loads(self):
        self.assertEqual(loads([[2,9],[7,3]], 0b10), (2,3))
        self.assertEqual(loads([[2,9],[7,3]], 0b01), (9,7))

    def test_analytic_one_qubit_interference(self):
        # |+>, phase -i applied to |1>, then exp(-i*pi/4*X):
        # amplitudes [0, -i], so only bit 1 is observed.
        a,b = distribution([0,1], [(math.pi/2, math.pi/4)])
        self.assertAlmostEqual(a, 0)
        self.assertAlmostEqual(b, 1)

    def test_two_qubit_tensor_factorization(self):
        gamma,beta = .81,.53
        a=distribution([0,2],[(gamma,beta)])
        b=distribution([0,3],[(gamma,beta)])
        ab=distribution([0,2,3,5],[(gamma,beta)])
        for actual, expected in zip(ab,[b[j]*a[i] for j in range(2) for i in range(2)]):
            self.assertAlmostEqual(actual,expected)

    def test_no_mixer_or_cost_is_uniform(self):
        for layer in [(1.3,0),(0,.72)]:
            self.assertTrue(all(abs(p-.25)<1e-12
                                for p in distribution([1,9,2,5],[layer])))

    def test_fixture_exact_optimum_and_heuristic_gap(self):
        x=evaluate(["A12.....B","34.##....",".5.##....",".6......."],64,20,21)
        self.assertEqual((x["assignments"],x["optimal_cost"],x["greedy_cost"]),(64,23,27))
        self.assertEqual(sum(len(v) for v in x["exact_example"].values()),6)
        self.assertGreater(x["qaoa"]["single_shot_optimal_probability"],1/64)

    def test_cli_reproducible_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            for sub in ["a","b"]:
                subprocess.run([sys.executable, str(HERE/"quantum_warehouse.py"),
                                "--out",str(Path(tmp)/sub)],check=True,capture_output=True)
            a,b=[Path(tmp)/x/"benchmark.json" for x in ("a","b")]
            self.assertEqual(a.read_bytes(),b.read_bytes())
            self.assertEqual(len(json.loads(a.read_text())),5)


if __name__=="__main__":
    unittest.main()
