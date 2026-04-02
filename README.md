# Cloud and Fog Resource Allocation with NSGA-II

Group 5 project for the Logic and Artificial Intelligence module. The application generates a synthetic workload and uses NSGA-II to search for assignments that minimize total modeled task delay and energy while respecting node capacities.

## Run

Use Python 3.9 or later. The command-line interface uses the standard library. The GUI also needs Tkinter and Matplotlib. On Linux distributions that package Tkinter separately, install your distribution's Tkinter package.

From the repository root:

```sh
python -m pip install -r requirements.txt
python src/gui.py
```

Choose the node types, workload size, and optimizer settings, then select **Start Optimization**. Use **Stop / Clear** to cancel a run or clear its results. Choose **Compare All Methods** to run binary tournament, random selection, and roulette wheel selection from the same generated workload and initial population.

To run the interactive CLI:

```sh
python src/NSGA.py
```

Press Enter at each prompt to use the defaults. The CLI uses a fixed seed for reproducible runs with the same settings.

## Read the results

- A schedule is feasible when the total size of tasks assigned to each node fits its capacity. The result table shows unique feasible assignments from the final population that no other retained schedule beats on both objectives or improves on one objective while tying the other.
- The two convergence charts track the lowest feasible delay and energy in each generation. Each minimum can come from a different schedule. Gaps indicate generations where the search found no feasible schedule.
- Comparison mode reports the final minimum for each objective and method. Roulette selection weights candidates by Pareto rank.
- The reported front is an approximation for the generated scenario. A run that finds no feasible schedule can be retried with more nodes or fewer tasks. The delay model sums task delays and includes a fixed urgency cost per urgent task, so urgency alone does not change the preferred assignment.

## Checks and project files

```sh
python -m unittest discover -s tests -v
```

- `src/NSGA.py` contains the optimizer and CLI.
- `src/gui.py` contains the Tkinter interface.
- `src/utils.py` defines the delay model constants.
- [Original course user manual](Group5%20User%20Manual.pdf) has screenshots of the original interface. Use the setup and launch instructions above for this version.
