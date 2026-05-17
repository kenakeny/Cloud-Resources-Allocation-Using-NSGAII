"""Select a scheduler while sharing one generation interface."""

from NSGA import evolve
from aco import evolve_aco
from pso import evolve_pso

ALGORITHMS = {'nsga2': 'NSGA-II', 'aco': 'Ant Colony Optimization', 'pso': 'Particle Swarm Optimization'}
ALGORITHM_RUNNERS = {'nsga2': evolve, 'aco': evolve_aco, 'pso': evolve_pso}


def evolve_schedule(algorithm, config, fog_nodes, cloud_nodes, tasks, *, seed=None):
    return ALGORITHM_RUNNERS[algorithm](config, fog_nodes, cloud_nodes, tasks, seed=seed)
