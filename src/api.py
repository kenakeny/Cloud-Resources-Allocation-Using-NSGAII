"""HTTP interface for the fog/cloud scheduling algorithms."""

from pathlib import Path
from random import Random
from typing import List, Literal, Optional

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator

from NSGA import generate_cloud_nodes, generate_fog_nodes, generate_tasks, objective_minima
from scheduler import ALGORITHMS, evolve_schedule

Algorithm = Literal['nsga2', 'aco', 'pso']


class InputModel(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class Node(InputModel):
    cpu: float = Field(ge=0.001, le=1_000_000)
    capacity: int = Field(gt=0, le=1_000_000)
    power_consumption: float = Field(ge=0, le=1_000_000)


class Task(InputModel):
    size: int = Field(gt=0, le=1_000_000)
    urgency: Literal[0, 1] = 0


class Workload(InputModel):
    fog_nodes: List[Node] = Field(default_factory=list, max_length=10)
    cloud_nodes: List[Node] = Field(default_factory=list, max_length=10)
    tasks: List[Task] = Field(min_length=1, max_length=50)

    @model_validator(mode='after')
    def require_nodes(self):
        if not (self.fog_nodes or self.cloud_nodes):
            raise ValueError('Provide at least one fog or cloud node.')
        return self


class RunSettings(InputModel):
    seed: int = Field(default=42, ge=0, le=2**53 - 1)
    pop_size: int = Field(default=40, ge=2, le=100)
    generations: int = Field(default=50, ge=1, le=200)
    mutation_rate: float = Field(default=0.1, ge=0, le=1)
    selection: Literal['1', '2', '3'] = '1'
    workload: Optional[Workload] = None

    def scenario(self):
        if self.workload is not None:
            return self.workload
        rng = Random(self.seed)
        return Workload(
            fog_nodes=[Node(**node) for node in generate_fog_nodes(2, rng)],
            cloud_nodes=[Node(**node) for node in generate_cloud_nodes(2, rng)],
            tasks=[Task(size=size, urgency=urgency) for size, urgency in generate_tasks(6, rng)],
        )


class OptimizationRequest(RunSettings):
    algorithm: Algorithm = 'nsga2'


class Solution(BaseModel):
    assignment: List[int]
    delay: float
    energy: float


class Generation(BaseModel):
    generation: int
    best_delay: Optional[float]
    best_energy: Optional[float]


class AlgorithmResult(BaseModel):
    algorithm: Algorithm
    front: List[Solution]
    history: List[Generation]


class OptimizationResult(AlgorithmResult):
    seed: int
    workload: Workload


class ComparisonResult(BaseModel):
    seed: int
    workload: Workload
    results: List[AlgorithmResult]


app = FastAPI(
    title='Fog and Cloud Scheduler',
    description='Search for feasible task assignments that balance modeled delay and energy.',
)
STATIC_DIR = Path(__file__).with_name('static')
app.mount('/dashboard-assets', StaticFiles(directory=STATIC_DIR), name='dashboard-assets')


@app.get('/', include_in_schema=False)
async def dashboard():
    return FileResponse(STATIC_DIR / 'index.html')


def run_algorithm(algorithm, settings, workload):
    fog = [node.model_dump() for node in workload.fog_nodes]
    cloud = [node.model_dump() for node in workload.cloud_nodes]
    tasks = [(task.size, task.urgency) for task in workload.tasks]
    config = settings.model_dump(include={'pop_size', 'generations', 'mutation_rate', 'selection'})
    history = []
    generations = evolve_schedule(algorithm, config, fog, cloud, tasks, seed=settings.seed)
    for number, front in enumerate(generations, start=1):
        delay, energy = objective_minima(front) if front else (None, None)
        history.append(Generation(generation=number, best_delay=delay, best_energy=energy))

    return AlgorithmResult(
        algorithm=algorithm,
        front=[Solution(assignment=assignment, delay=delay, energy=energy)
               for assignment, (delay, energy) in sorted(front, key=lambda entry: entry[1])],
        history=history,
    )


@app.get('/health')
async def health():
    return {'status': 'ok'}


@app.get('/algorithms')
async def algorithms():
    return ALGORITHMS


@app.post('/optimize', response_model=OptimizationResult)
def optimize(request: OptimizationRequest):
    workload = request.scenario()
    result = run_algorithm(request.algorithm, request, workload)
    return OptimizationResult(seed=request.seed, workload=workload, **result.model_dump())


@app.post('/compare', response_model=ComparisonResult)
def compare(request: RunSettings):
    workload = request.scenario()
    return ComparisonResult(
        seed=request.seed,
        workload=workload,
        results=[run_algorithm(algorithm, request, workload) for algorithm in ALGORITHMS],
    )
