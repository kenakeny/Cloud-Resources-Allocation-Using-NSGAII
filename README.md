# Cloud and Fog Resource Allocation

Multi-objective task scheduler for cloud and fog nodes using **NSGA-II**, **Ant Colony Optimization (ACO)**, and **Particle Swarm Optimization (PSO)**. It searches for feasible assignments that minimize total modeled task delay and energy consumption while respecting node capacities, served via a FastAPI web dashboard, Tkinter desktop GUI, CLI, and Docker image.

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

## FastAPI

From the repository root:

```sh
python -m pip install -r requirements-api.txt
python -m uvicorn --app-dir src api:app
```

Open the [Cloud Allocation Lab dashboard](http://127.0.0.1:8000/) to run optimizers, compare Pareto fronts and convergence, and inspect task assignments. The dashboard starts with a generated example. Use **Advanced settings** to paste a custom workload or configure NSGA-II.

Open [Swagger UI](http://127.0.0.1:8000/docs) to inspect the request schemas and call the API directly.

| Request | Result |
| --- | --- |
| `GET /health` | Service status |
| `GET /algorithms` | Available optimizer IDs and names |
| `POST /optimize` | Feasible Pareto front and convergence history for one optimizer |
| `POST /compare` | Front and history for all three optimizers on a shared workload |

For example, send `{"algorithm":"aco","seed":42,"generations":20}` to `POST /optimize`. Use `nsga2`, `aco`, or `pso` as the algorithm ID. Send the same settings without the algorithm field to `POST /compare`.

Both endpoints generate a seeded workload by default. To supply your own, pass a `workload` object with `fog_nodes`, `cloud_nodes`, and `tasks`. Nodes take `cpu`, `capacity`, and `power_consumption`. Tasks take `size` and optional `urgency` (0 or 1).

An assignment gives one zero-based node index per input task, with fog nodes indexed before cloud nodes. If a run finds no feasible schedule, the front is empty. Individual generations with no feasible schedule use JSON `null` for both objective minima. Invalid inputs return HTTP 422.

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

Install `requirements-api.txt` to include the HTTP regression tests.

## CI and container releases

GitHub Actions runs the test suite on Python 3.10 and 3.12 and checks the dashboard JavaScript on pull requests and pushes to `main`. A pushed version tag such as `v1.0.0` also builds the API image, smoke-tests its health endpoint and dashboard, and publishes the tested image to `ghcr.io/<owner>/<repository>:v1.0.0`.

To run the same container locally:

```sh
docker build -t cloud-allocation-lab .
docker run --rm -p 127.0.0.1:8000:8000 cloud-allocation-lab
```

Open the [dashboard](http://127.0.0.1:8000/) once the container is running.

- `src/NSGA.py` contains the optimizer and CLI.
- `src/aco.py`, `src/pso.py`, and `src/swarm.py` implement the swarm optimizers and their shared archive.
- `src/gui.py` contains the Tkinter interface.
- `src/api.py` serves the FastAPI interface.
- `src/utils.py` defines the delay model constants.
- [Original course user manual](Group5%20User%20Manual.pdf) has screenshots of the original Tkinter interface from the initial Logic & AI module project. Use the setup and launch instructions above for this version.

## License

MIT — see [LICENSE](LICENSE).
