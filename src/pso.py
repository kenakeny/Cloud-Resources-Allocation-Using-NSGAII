"""Discrete multiobjective particle swarm optimization for task assignment."""

from random import Random

from NSGA import score_solution, solution_a_dominates_b
from swarm import ParetoArchive, validate_search


def repair_capacity(assignment, sizes, capacities):
    """Move tasks from overloaded nodes into slots where they fit."""
    spare = list(capacities)
    for node, size in zip(assignment, sizes):
        spare[node] -= size
    if min(spare) >= 0:
        return

    # shortcut: repair uses single-task moves, use swaps if tight packing needs them.
    for task, size in sorted(enumerate(sizes), key=lambda item: item[1], reverse=True):
        source = assignment[task]
        if spare[source] >= 0:
            continue
        destination = min(
            (node for node, remaining in enumerate(spare) if remaining >= size),
            key=spare.__getitem__,
            default=None,
        )
        if destination is not None:
            assignment[task] = destination
            spare[source] += size
            spare[destination] -= size


def move_particle(position, velocity, personal, guide, node_count, rng):
    # Each velocity is a distribution of preferences over categorical node IDs.
    next_position = []
    for node, preferences, personal_node, guide_node in zip(position, velocity, personal, guide):
        for alternative, weight in list(preferences.items()):
            if weight < 0.08:
                del preferences[alternative]
            else:
                preferences[alternative] = 0.6 * weight
        if personal_node != node:
            preferences[personal_node] = preferences.get(personal_node, 0.0) + rng.random()
        if guide_node != node:
            preferences[guide_node] = preferences.get(guide_node, 0.0) + 1.4 * rng.random()

        if rng.random() < 0.04:
            next_position.append(rng.randrange(node_count))
        else:
            weights = dict(preferences)
            weights[node] = weights.get(node, 0.0) + 1.0
            next_position.append(rng.choices(tuple(weights), weights=tuple(weights.values()))[0])
    return next_position


def evolve_pso(config, fog_nodes, cloud_nodes, tasks, *, seed=None):
    """Yield the swarm's bounded archive of feasible trade-offs per iteration."""
    nodes = [*fog_nodes, *cloud_nodes]
    validate_search(config, len(nodes), tasks)
    size = config['pop_size']
    rng = Random(seed)
    archive = ParetoArchive(size)
    capacities = [node['capacity'] for node in nodes]
    sizes = [task_size for task_size, _ in tasks]
    positions = [[rng.randrange(len(nodes)) for _ in tasks] for _ in range(size)]
    velocities = [[{} for _ in tasks] for _ in positions]
    personal_bests = []

    for generation in range(config['generations']):
        if generation:
            positions = [
                move_particle(
                    position, velocity, personal, rng.choice(archive.leaders)[0], len(nodes), rng
                )
                for position, velocity, (personal, _) in zip(positions, velocities, personal_bests)
            ]
        candidates = []
        for index, position in enumerate(positions):
            repair_capacity(position, sizes, capacities)
            fitness = score_solution(position, fog_nodes, cloud_nodes, tasks)
            candidate = (position, fitness)
            candidates.append(candidate)
            if not generation:
                personal_bests.append(candidate)
            else:
                _, previous = personal_bests[index]
                if solution_a_dominates_b(fitness, previous) or (
                    fitness != previous
                    and not solution_a_dominates_b(previous, fitness)
                    and rng.random() < 0.5
                ):
                    personal_bests[index] = candidate

        archive.update(candidates)
        yield archive.front()
