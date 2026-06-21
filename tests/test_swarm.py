import itertools
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aco import evolve_aco
from pso import evolve_pso
from swarm import ParetoArchive
from utils import (
    CLOUD_BASE_DELAY, CLOUD_DELAY_FACTOR, FOG_BASE_DELAY, FOG_DELAY_FACTOR,
    URGENCY_PENALTY,
)


ALGORITHMS = (evolve_aco, evolve_pso)


def dominates(first, second):
    return first != second and all(a <= b for a, b in zip(first, second))


class SwarmTests(unittest.TestCase):
    def setUp(self):
        self.fog = [{"cpu": 10, "capacity": 5, "power_consumption": 3}]
        self.cloud = [{"cpu": 25, "capacity": 10, "power_consumption": 1}]
        self.tasks = [(5, 0), (5, 1)]
        self.config = {"pop_size": 24, "generations": 12, "mutation_rate": 0.2}

    def schedule_score(self, assignment):
        nodes = self.fog + self.cloud
        loads = [0] * len(nodes)
        delay = energy = 0.0
        for node_id, (size, urgency) in zip(assignment, self.tasks):
            node = nodes[node_id]
            loads[node_id] += size
            if node_id < len(self.fog):
                base, factor = FOG_BASE_DELAY, FOG_DELAY_FACTOR
            else:
                base, factor = CLOUD_BASE_DELAY, CLOUD_DELAY_FACTOR
            delay += base + factor * size / node["cpu"] + urgency * URGENCY_PENALTY
            energy += size * node["power_consumption"] / node["cpu"]
        if any(load > node["capacity"] for load, node in zip(loads, nodes)):
            return None
        return round(delay, 8), round(energy, 8)

    def test_seeded_runs_find_both_tradeoffs_without_invalid_schedules(self):
        scores = {
            self.schedule_score(candidate)
            for candidate in itertools.product(range(2), repeat=len(self.tasks))
        }
        scores.discard(None)
        expected = {score for score in scores if not any(dominates(other, score) for other in scores)}
        self.assertEqual(len(expected), 2)

        for evolve in ALGORITHMS:
            with self.subTest(algorithm=evolve.__name__):
                args = (self.config, self.fog, self.cloud, self.tasks)
                generations = list(evolve(*args, seed=42))
                self.assertEqual(len(generations), self.config["generations"])
                self.assertEqual(generations, list(evolve(*args, seed=42)))

                for front in generations:
                    self.assertEqual(len({tuple(assignment) for assignment, _ in front}), len(front))
                    returned_scores = []
                    for assignment, (delay, energy) in front:
                        self.assertEqual(len(assignment), len(self.tasks))
                        self.assertTrue(all(node_id in (0, 1) for node_id in assignment))
                        reported = round(delay, 8), round(energy, 8)
                        self.assertEqual(reported, self.schedule_score(assignment))
                        returned_scores.append(reported)
                    self.assertFalse(any(
                        dominates(first, second)
                        for first in returned_scores for second in returned_scores
                    ))

                self.assertEqual(
                    {(round(delay, 8), round(energy, 8)) for _, (delay, energy) in generations[-1]},
                    expected,
                )

    def test_impossible_runs_never_report_a_schedule(self):
        for evolve in ALGORITHMS:
            with self.subTest(algorithm=evolve.__name__):
                generations = list(evolve(self.config, self.fog, [], self.tasks, seed=42))
                self.assertEqual(generations, [[] for _ in range(self.config["generations"])])

    def test_empty_infrastructure_is_rejected(self):
        for evolve in ALGORITHMS:
            with self.subTest(algorithm=evolve.__name__), self.assertRaises(ValueError):
                next(evolve(self.config, [], [], self.tasks, seed=42))


class ParetoArchiveTests(unittest.TestCase):
    def test_public_front_keeps_feasible_tradeoffs_and_respects_limit(self):
        archive = ParetoArchive(2)
        archive.update([
            ([0, 0], (1.0, 1.0, 5)),
            ([0, 1], (2.0, 2.0, 1)),
        ])
        self.assertEqual(archive.front(), [])
        self.assertTrue(archive.leaders)
        self.assertTrue(all(score[2] == 1 for _, score in archive.leaders))

        archive.update([
            ([0, 1], (3.0, 3.0, 0)),
            ([1, 0], (2.0, 4.0, 0)),
            ([1, 1], (4.0, 2.0, 0)),
            ([2, 0], (5.0, 5.0, 0)),
        ])
        self.assertCountEqual(archive.front(), [([1, 0], (2.0, 4.0)), ([1, 1], (4.0, 2.0))])


if __name__ == "__main__":
    unittest.main()
