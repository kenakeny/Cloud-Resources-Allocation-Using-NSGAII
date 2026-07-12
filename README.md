# Cloud and Fog Resource Allocation

Group 5 project for the Logic and Artificial Intelligence module. Choose NSGA-II, Ant Colony Optimization (ACO), or Particle Swarm Optimization (PSO) to search for assignments that minimize total modeled task delay and energy while respecting node capacities.

## Run

Use Python 3.9 or later. The command-line interface uses the standard library. The GUI also needs Tkinter and Matplotlib. On Linux distributions that package Tkinter separately, install your distribution's Tkinter package.

From the repository root:

```sh
python -m pip install -r requirements.txt
python src/gui.py
```

Choose the node types, workload size, and optimizer settings, then select **Start Optimization**. Use **Stop / Clear** to cancel a run or clear its results.

- **Compare Algorithms** runs NSGA-II with binary tournament, ACO, and PSO on the same generated workload, with the same population size and generation count. Each optimizer initializes its own search.
- **Compare All Methods** runs the three NSGA-II selection strategies from the same generated workload and initial population.

To run the interactive CLI:

```sh
python src/NSGA.py
python src/NSGA.py --algorithm aco
python src/NSGA.py --algorithm pso
```

Press Enter at each prompt to use the defaults. The CLI uses a fixed seed for reproducible runs with the same settings.

## Read the results

- A schedule is feasible when the total size of tasks assigned to each node fits its capacity. The result table shows feasible assignments on the optimizer's final trade-off front. A schedule is dominated if another schedule is at least as good on both objectives and better on at least one.
- The two convergence charts track the lowest feasible delay and energy in each generation. Each minimum can come from a different schedule. Gaps indicate generations where the search found no feasible schedule.
- Comparison modes report the final minimum for each objective and run. Roulette selection weights candidates by Pareto rank.
- The reported front is an approximation for the generated scenario. A run that finds no feasible schedule can be retried with more nodes or fewer tasks. The delay model sums task delays and includes a fixed urgency cost per urgent task, so urgency alone does not change the preferred assignment.

## Phase 2 extensions

- **ACO** places larger tasks first, favors nodes with available capacity, and uses separate pheromone trails for the best delay and energy assignments.
- **PSO** moves task assignments toward personal bests and Pareto archive leaders. It tries to move tasks off overloaded nodes into available capacity. This repair moves one task at a time, so schedules that require swaps may still need to be found by the search.
- Both swarm optimizers keep a bounded archive of trade-offs, with one assignment per retained delay and energy pair. The archive only reports feasible assignments.

## Checks and project files

```sh
python -m unittest discover -s tests -v
```

- `src/NSGA.py` contains the optimizer and CLI.
- `src/aco.py`, `src/pso.py`, and `src/swarm.py` implement the swarm optimizers and their shared archive.
- `src/gui.py` contains the Tkinter interface.
- `src/utils.py` defines the delay model constants.
- [Original course user manual](Group5%20User%20Manual.pdf) has screenshots of the original interface. Use the setup and launch instructions above for this version.
