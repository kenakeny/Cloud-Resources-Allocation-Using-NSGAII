"""Capacity-aware Pareto archive shared by the swarm optimizers."""

from NSGA import crowding_distances, solution_a_dominates_b, validate_search


class ParetoArchive:
    def __init__(self, limit):
        if limit < 1:
            raise ValueError("Archive limit must be positive.")
        self.limit = limit
        self.leaders = []

    def update(self, candidates):
        leaders = {fitness: chromosome for chromosome, fitness in self.leaders}
        for chromosome, fitness in candidates:
            # Keep one representative per objective pair so ties cannot fill the archive.
            if fitness in leaders:
                continue
            if any(solution_a_dominates_b(other, fitness) for other in leaders):
                continue
            leaders = {
                other: assignment for other, assignment in leaders.items()
                if not solution_a_dominates_b(fitness, other)
            }
            leaders[fitness] = tuple(chromosome)

        scored = [(chromosome, fitness) for fitness, chromosome in leaders.items()]
        if len(scored) > self.limit:
            distances = crowding_distances(scored, range(len(scored)))
            indices = sorted(distances, key=distances.get, reverse=True)[:self.limit]
            scored = [scored[index] for index in indices]
        self.leaders = scored

    def front(self):
        return [
            (list(chromosome), (delay, energy))
            for chromosome, (delay, energy, overload) in self.leaders if not overload
        ]
