import argparse
import random

from utils import (
    CLOUD_BASE_DELAY, CLOUD_DELAY_FACTOR, FOG_BASE_DELAY, FOG_DELAY_FACTOR,
    URGENCY_PENALTY,
)

SELECTION_METHODS = {
    '1': 'Binary Tournament',
    '2': 'Random Selection',
    '3': 'Roulette Wheel',
}

INPUT_LIMITS = {
    'num_fog': ('Fog nodes', 2, 10),
    'num_cloud': ('Cloud nodes', 2, 10),
    'num_tasks': ('Tasks', 5, 50),
    'pop_size': ('Population size', 20, 100),
    'generations': ('Generations', 10, 200),
    'mutation_rate': ('Mutation rate', 0.0, 1.0),
}


def validate_configuration(config):
    if not (config['use_fog'] or config['use_cloud']):
        raise ValueError("Enable at least one node type.")
    for field, (label, minimum, maximum) in INPUT_LIMITS.items():
        if field == 'num_fog' and not config['use_fog']:
            continue
        if field == 'num_cloud' and not config['use_cloud']:
            continue
        if not minimum <= config[field] <= maximum:
            raise ValueError(f"{label} must be between {minimum} and {maximum}.")


def get_user_configuration(algorithm='nsga2'):
    print("FOG-CLOUD TASK SCHEDULER CONFIGURATION")
    config = {}
    for node_type in ('fog', 'cloud'):
        answer = input(f"Use {node_type} nodes? (yes/no) [yes]: ").strip().lower()
        if answer not in ('', 'yes', 'y', 'no', 'n'):
            raise ValueError("Enter yes or no for each node type.")
        config[f'use_{node_type}'] = answer not in ('no', 'n')

    if not (config['use_fog'] or config['use_cloud']):
        raise ValueError("Enable at least one node type.")
    defaults = (2, 2, 6, 40, 50, 0.1)
    for (field, (label, minimum, maximum)), default in zip(INPUT_LIMITS.items(), defaults):
        if field in ('num_fog', 'num_cloud') and not config[field.replace('num_', 'use_')]:
            continue
        if field == 'mutation_rate' and algorithm != 'nsga2':
            config[field] = default
            continue
        value = input(f"{label} [{minimum}-{maximum}] (default {default}): ").strip()
        config[field] = type(default)(value) if value else default

    if algorithm == 'nsga2':
        for key, name in SELECTION_METHODS.items():
            print(f"{key}. {name}")
        config['selection'] = input("Selection method [1]: ").strip() or '1'
    validate_configuration(config)
    return config


def generate_fog_nodes(num_nodes, rng=random):
    return [
        {"cpu": rng.randint(8, 15), "capacity": rng.randint(30, 50),
         "power_consumption": round(rng.uniform(2.5, 4.0), 2)}
        for _ in range(num_nodes)
    ]


def generate_cloud_nodes(num_nodes, rng=random):
    return [
        {"cpu": rng.randint(20, 30), "capacity": rng.randint(80, 120),
         "power_consumption": round(rng.uniform(1.0, 1.5), 2)}
        for _ in range(num_nodes)
    ]


def generate_tasks(num_tasks, rng=random):
    return [(rng.randint(5, 25), rng.randrange(2)) for _ in range(num_tasks)]


def calculate_task_delay(task_size, urgency, node, is_fog_node=True):
    base_delay = FOG_BASE_DELAY if is_fog_node else CLOUD_BASE_DELAY
    delay_factor = FOG_DELAY_FACTOR if is_fog_node else CLOUD_DELAY_FACTOR
    return base_delay + delay_factor * task_size / node["cpu"] + URGENCY_PENALTY * urgency


def calculate_energy_consumption(task_size, node, is_fog_node=True):
    return node["power_consumption"] * (task_size / node["cpu"])


def score_solution(chromosome, fog_nodes, cloud_nodes, tasks):
    nodes = [*fog_nodes, *cloud_nodes]
    loads = [0] * len(nodes)
    delay = energy = 0.0
    if len(chromosome) != len(tasks):
        raise ValueError("Each task needs exactly one node assignment.")
    for node_id, (size, urgency) in zip(chromosome, tasks):
        if not 0 <= node_id < len(nodes):
            raise ValueError("An assignment refers to an unknown node.")
        node = nodes[node_id]
        loads[node_id] += size
        delay += calculate_task_delay(size, urgency, node, node_id < len(fog_nodes))
        energy += calculate_energy_consumption(size, node)
    overload = sum(max(0, load - node["capacity"]) for load, node in zip(loads, nodes))
    return delay, energy, overload


def evaluate_solution(chromosome, fog_nodes, cloud_nodes, tasks):
    """Return the modeled delay and energy for an assignment."""
    delay, energy, _ = score_solution(chromosome, fog_nodes, cloud_nodes, tasks)
    return delay, energy


def solution_a_dominates_b(fitness_a, fitness_b):
    if len(fitness_a) == 3 and fitness_a[2] != fitness_b[2]:
        return fitness_a[2] < fitness_b[2]
    delay_a, energy_a = fitness_a[0], fitness_a[1]
    delay_b, energy_b = fitness_b[0], fitness_b[1]
    return (delay_a <= delay_b and energy_a <= energy_b
            and (delay_a < delay_b or energy_a < energy_b))


def fast_nondominated_sort(population):
    # Equal fitness values share a rank and need only one pairwise comparison.
    groups = {}
    for index, (_, fitness) in enumerate(population):
        groups.setdefault(fitness, []).append(index)
    scores = list(groups)
    dominated = [[] for _ in scores]
    domination_count = [0] * len(scores)
    for p, a in enumerate(scores):
        for q in range(p + 1, len(scores)):
            b = scores[q]
            if solution_a_dominates_b(a, b):
                dominated[p].append(q)
                domination_count[q] += 1
            elif solution_a_dominates_b(b, a):
                dominated[q].append(p)
                domination_count[p] += 1

    front = [index for index, count in enumerate(domination_count) if count == 0]
    fronts = []
    while front:
        fronts.append([index for p in front for index in groups[scores[p]]])
        next_front = []
        for p in front:
            for q in dominated[p]:
                domination_count[q] -= 1
                if domination_count[q] == 0:
                    next_front.append(q)
        front = next_front
    return fronts


def crowding_distances(population, front):
    distances = dict.fromkeys(front, 0.0)
    if len(front) <= 2:
        return dict.fromkeys(front, float('inf'))
    for objective in range(2):
        ordered = sorted(front, key=lambda index: population[index][1][objective])
        values = [population[index][1][objective] for index in ordered]
        span = values[-1] - values[0]
        if span == 0:
            continue
        distances[ordered[0]] = distances[ordered[-1]] = float('inf')
        for offset in range(1, len(ordered) - 1):
            distances[ordered[offset]] += (values[offset + 1] - values[offset - 1]) / span
    return distances


def rank_population(population, limit):
    survivors = []
    priorities = []
    for rank, front in enumerate(fast_nondominated_sort(population)):
        distances = crowding_distances(population, front)
        remaining = limit - len(survivors)
        if len(front) > remaining:
            front = sorted(front, key=distances.get, reverse=True)[:remaining]
        survivors.extend(population[index] for index in front)
        priorities.extend((rank, -distances[index]) for index in front)
        if len(survivors) == limit:
            break
    return survivors, priorities


def single_point_crossover(parent1, parent2, num_tasks, rng=random):
    if num_tasks == 1:
        return parent1[:]
    point = rng.randrange(1, num_tasks)
    return parent1[:point] + parent2[point:]


def mutate_chromosome(chromosome, num_fog, num_cloud, mutation_rate, rng=random):
    for index in range(len(chromosome)):
        if rng.random() < mutation_rate:
            chromosome[index] = rng.randrange(num_fog + num_cloud)
    return chromosome


def validate_search(config, node_count, tasks):
    if min(config['pop_size'], config['generations'], node_count, len(tasks)) < 1:
        raise ValueError("Population, generations, nodes and tasks must be positive.")
    if not 0 <= config.get('mutation_rate', 0.1) <= 1:
        raise ValueError("Mutation rate must be between 0 and 1.")


def evolve(config, fog_nodes, cloud_nodes, tasks, *, seed=None):
    """Yield the feasible Pareto front after each generation."""
    size = config['pop_size']
    generations = config['generations']
    mutation_rate = config['mutation_rate']
    selection = config.get('selection', '1')
    node_count = len(fog_nodes) + len(cloud_nodes)
    validate_search(config, node_count, tasks)
    if selection not in SELECTION_METHODS:
        raise ValueError("Select tournament, random, or roulette (1, 2, or 3).")
    rng = random.Random(seed)

    def individual(chromosome):
        return chromosome, score_solution(chromosome, fog_nodes, cloud_nodes, tasks)

    population = [
        individual([rng.randrange(node_count) for _ in tasks]) for _ in range(size)
    ]
    population, priorities = rank_population(population, size)
    indices = range(size)
    for _ in range(generations):
        if selection == '1':
            parents = [
                min(rng.choices(indices, k=2), key=priorities.__getitem__)
                for _ in range(2 * size)
            ]
        elif selection == '2':
            parents = rng.choices(indices, k=2 * size)
        else:
            weights = [1 / (1 + rank) for rank, _ in priorities]
            parents = rng.choices(indices, weights=weights, k=2 * size)

        offspring = []
        for a, b in zip(parents[::2], parents[1::2]):
            child = single_point_crossover(population[a][0], population[b][0], len(tasks), rng)
            mutate_chromosome(child, len(fog_nodes), len(cloud_nodes), mutation_rate, rng)
            offspring.append(individual(child))
        population, priorities = rank_population(population + offspring, size)

        front = {}
        for (chromosome, (delay, energy, overload)), (rank, _) in zip(population, priorities):
            if rank != 0 or overload:
                break
            front[tuple(chromosome)] = (delay, energy)
        yield [(list(chromosome), fitness) for chromosome, fitness in front.items()]


def objective_minima(front):
    return tuple(min(values) for values in zip(*(fitness for _, fitness in front)))


def run_nsga2_optimization(config, fog_nodes, cloud_nodes, tasks, *, seed=None):
    """Run the optimizer to completion and return its feasible Pareto front."""
    for front in evolve(config, fog_nodes, cloud_nodes, tasks, seed=seed):
        pass
    return front


def main():
    from scheduler import ALGORITHMS, evolve_schedule

    parser = argparse.ArgumentParser(description="Optimize a fog/cloud task allocation.")
    parser.add_argument('--algorithm', choices=ALGORITHMS, default='nsga2')
    algorithm = parser.parse_args().algorithm
    try:
        config = get_user_configuration(algorithm)
        rng = random.Random(42)
        fog_nodes = generate_fog_nodes(config['num_fog'], rng) if config['use_fog'] else []
        cloud_nodes = generate_cloud_nodes(config['num_cloud'], rng) if config['use_cloud'] else []
        tasks = generate_tasks(config['num_tasks'], rng)
        print(f"Running {ALGORITHMS[algorithm]}")
        generations = evolve_schedule(algorithm, config, fog_nodes, cloud_nodes, tasks, seed=42)
        for generation, front in enumerate(generations, start=1):
            if front:
                delay, energy = objective_minima(front)
                print(f"Generation {generation}: Best delay={delay:.2f}, best energy={energy:.2f}")
            else:
                print(f"Generation {generation}: No feasible schedule found.")
    except (ValueError, EOFError) as error:
        raise SystemExit(f"Configuration error: {error or 'input ended unexpectedly'}") from None

    if not front:
        print("No feasible schedule found. Try adding nodes or reducing the task count.")
        return

    print("\nFINAL PARETO FRONT")
    for solution, (delay, energy) in front:
        assignments = []
        for task, node in enumerate(solution, start=1):
            label = f"Fog {node}" if node < len(fog_nodes) else f"Cloud {node - len(fog_nodes)}"
            assignments.append(f"Task {task} -> {label}")
        print(f"{', '.join(assignments)}\n  Delay: {delay:.2f}, Energy: {energy:.2f}")


if __name__ == "__main__":
    main()
