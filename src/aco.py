from random import Random

from NSGA import calculate_energy_consumption, calculate_task_delay, score_solution
from swarm import ParetoArchive, validate_search


def _normalized_costs(values):
    minimum = min(values)
    span = max(values) - minimum
    if span == 0:
        return [0.0] * len(values)
    return [(value - minimum) / span for value in values]


def _construct_assignment(capacities, sizes, order, trails, costs, preference, rng):
    remaining = capacities.copy()
    assignment = [0] * len(sizes)
    for task in order:
        size = sizes[task]
        choices = [node for node, capacity in enumerate(remaining) if capacity >= size]
        if not choices:
            # Prefer the smallest incremental overload when no node can fit the task.
            most_room = max(0, max(remaining))
            choices = [node for node, room in enumerate(remaining) if max(0, room) == most_room]
        weights = []
        for node in choices:
            delay_trail, energy_trail = trails[task][node]
            delay_cost, energy_cost = costs[task][node]
            pheromone = preference * delay_trail + (1 - preference) * energy_trail
            cost = preference * delay_cost + (1 - preference) * energy_cost
            weights.append(pheromone / (1 + cost) ** 2)
        node = rng.choices(choices, weights, k=1)[0]
        assignment[task] = node
        remaining[node] -= size
    return assignment


def evolve_aco(config, fog_nodes, cloud_nodes, tasks, *, seed=None):
    """Construct capacity-aware schedules and reinforce both objective extremes."""
    nodes = [*fog_nodes, *cloud_nodes]
    validate_search(config, len(nodes), tasks)
    colony_size = config['pop_size']
    rng = Random(seed)
    archive = ParetoArchive(colony_size)
    capacities = [node['capacity'] for node in nodes]
    sizes = [size for size, _ in tasks]
    order = sorted(range(len(tasks)), key=sizes.__getitem__, reverse=True)
    trails = [[[1.0, 1.0] for _ in nodes] for _ in tasks]
    costs = []
    for size, urgency in tasks:
        delays = [calculate_task_delay(size, urgency, node, index < len(fog_nodes))
                  for index, node in enumerate(nodes)]
        energies = [calculate_energy_consumption(size, node) for node in nodes]
        costs.append(list(zip(_normalized_costs(delays), _normalized_costs(energies))))

    for _ in range(config['generations']):
        candidates = []
        for ant in range(colony_size):
            preference = ant / (colony_size - 1) if colony_size > 1 else rng.random()
            assignment = _construct_assignment(capacities, sizes, order, trails, costs, preference, rng)
            candidates.append((assignment, score_solution(assignment, fog_nodes, cloud_nodes, tasks)))
        archive.update(candidates)

        for row in trails:
            for pair in row:
                pair[0] = max(0.1, 0.8 * pair[0])
                pair[1] = max(0.1, 0.8 * pair[1])
        for objective in range(2):
            leader, _ = min(archive.leaders, key=lambda entry: (
                entry[1][objective], entry[1][1 - objective]
            ))
            for task, node in enumerate(leader):
                trails[task][node][objective] += 0.2

        yield archive.front()
