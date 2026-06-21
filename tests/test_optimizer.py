import itertools
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from NSGA import (
    evaluate_solution, objective_minima, rank_population,
    run_nsga2_optimization, score_solution, solution_a_dominates_b,
)


class OptimizerTests(unittest.TestCase):
    def setUp(self):
        self.fog = [{"cpu": 10, "capacity": 5, "power_consumption": 3}]
        self.cloud = [{"cpu": 25, "capacity": 10, "power_consumption": 1}]
        self.tasks = [(5, 0), (5, 1)]
        self.config = {"pop_size": 20, "generations": 5, "mutation_rate": 0.2}

    def test_all_methods_match_the_small_exhaustive_front(self):
        feasible = {}
        for assignment in itertools.product(range(2), repeat=len(self.tasks)):
            delay, energy, overload = score_solution(assignment, self.fog, self.cloud, self.tasks)
            if overload == 0:
                feasible[assignment] = (delay, energy)
        expected = {
            assignment: fitness for assignment, fitness in feasible.items()
            if not any(solution_a_dominates_b(other, fitness) for other in feasible.values())
        }

        for method in ('1', '2', '3'):
            with self.subTest(method=method):
                config = dict(self.config, selection=method)
                front = run_nsga2_optimization(config, self.fog, self.cloud, self.tasks, seed=42)
                self.assertEqual({tuple(a): fitness for a, fitness in front}, expected)
                self.assertEqual(len(front), len(expected))
                self.assertEqual(
                    front, run_nsga2_optimization(config, self.fog, self.cloud, self.tasks, seed=42)
                )

    def test_infeasible_runs_return_no_schedule(self):
        self.assertEqual(
            run_nsga2_optimization(self.config, self.fog, [], self.tasks, seed=42), []
        )

    def test_crowding_keeps_both_objective_extremes(self):
        population = [(None, fitness) for fitness in [(3, 3), (2, 4), (1, 5), (5, 1)]]
        survivors, _ = rank_population(population, 2)
        self.assertCountEqual([fitness for _, fitness in survivors], [(1, 5), (5, 1)])
        self.assertEqual(objective_minima(survivors), (1, 1))

    def test_invalid_assignments_are_rejected(self):
        for chromosome in ([-1, 0], [0], [0, 2]):
            with self.subTest(chromosome=chromosome), self.assertRaises(ValueError):
                evaluate_solution(chromosome, self.fog, self.cloud, self.tasks)

    def test_one_task_can_evolve(self):
        front = run_nsga2_optimization(self.config, self.fog, self.cloud, [(5, 0)], seed=42)
        self.assertCountEqual([assignment for assignment, _ in front], [[0], [1]])

    def test_cli_defaults_reach_final_front(self):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "src" / "NSGA.py")],
            input="\n" * 9, text=True, capture_output=True, check=True, timeout=15,
        )
        self.assertIn("FINAL PARETO FRONT", result.stdout)
        self.assertIn("Generation 50:", result.stdout)

    def test_cli_rejects_out_of_range_configuration(self):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "src" / "NSGA.py")],
            input="\n\n\n\n0\n\n\n\n\n", text=True, capture_output=True, timeout=15,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("Tasks must be between 5 and 50", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_cli_can_select_either_swarm(self):
        for algorithm, label in (('aco', 'Ant Colony Optimization'),
                                 ('pso', 'Particle Swarm Optimization')):
            with self.subTest(algorithm=algorithm):
                result = subprocess.run(
                    [sys.executable, "-B", str(ROOT / "src" / "NSGA.py"), "--algorithm", algorithm],
                    input="\n" * 7, text=True, capture_output=True, check=True, timeout=15,
                )
                self.assertIn(f"Running {label}", result.stdout)
                self.assertIn("FINAL PARETO FRONT", result.stdout)


if __name__ == "__main__":
    unittest.main()
