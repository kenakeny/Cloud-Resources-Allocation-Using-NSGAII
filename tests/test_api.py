import importlib.util
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

HAS_API_DEPS = all(importlib.util.find_spec(module) for module in ('fastapi', 'httpx'))


@unittest.skipUnless(HAS_API_DEPS, 'Install requirements-api.txt to run HTTP tests.')
class APITests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from httpx import ASGITransport, AsyncClient
        from api import app

        self.client = AsyncClient(
            transport=ASGITransport(app=app), base_url='http://test',
        )
        self.addAsyncCleanup(self.client.aclose)

    async def test_health_algorithms_and_openapi(self):
        self.assertEqual((await self.client.get('/health')).json(), {'status': 'ok'})
        self.assertEqual(set((await self.client.get('/algorithms')).json()), {'nsga2', 'aco', 'pso'})
        schema = (await self.client.get('/openapi.json')).json()
        self.assertIn('/optimize', schema['paths'])
        self.assertIn('/compare', schema['paths'])

    async def test_dashboard_and_assets_are_served(self):
        page = await self.client.get('/')
        self.assertEqual(page.status_code, 200)
        self.assertIn('Optimize task allocation', page.text)
        for filename in ('dashboard.css', 'dashboard.js'):
            asset = await self.client.get(f'/dashboard-assets/{filename}')
            self.assertEqual(asset.status_code, 200)
            self.assertTrue(asset.content)

    async def test_comparison_matches_individual_runs_on_same_workload(self):
        settings = {'seed': 7, 'generations': 3, 'pop_size': 20}
        response = await self.client.post('/compare', json=settings)
        self.assertEqual(response.status_code, 200, response.text)
        comparison = response.json()
        workload = comparison['workload']
        self.assertEqual([result['algorithm'] for result in comparison['results']],
                         ['nsga2', 'aco', 'pso'])
        for result in comparison['results']:
            response = await self.client.post('/optimize', json={
                **settings, 'algorithm': result['algorithm'], 'workload': workload,
            })
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json(), {
                **result, 'workload': workload, 'seed': settings['seed'],
            })
            self.assertEqual(len(result['history']), 3)
            self.assertTrue(result['front'])
            capacities = [node['capacity'] for node in workload['fog_nodes'] + workload['cloud_nodes']]
            for solution in result['front']:
                assignment = solution['assignment']
                self.assertEqual(len(assignment), len(workload['tasks']))
                loads = [0] * len(capacities)
                for node, task in zip(assignment, workload['tasks']):
                    self.assertIn(node, range(len(capacities)))
                    loads[node] += task['size']
                self.assertTrue(all(load <= cap for load, cap in zip(loads, capacities)))

    async def test_infeasible_workload_has_empty_front_and_null_minima(self):
        response = await self.client.post('/optimize', json={
            'generations': 2,
            'workload': {
                'fog_nodes': [{'cpu': 10, 'capacity': 1, 'power_consumption': 2}],
                'tasks': [{'size': 2}],
            },
        })
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['front'], [])
        self.assertEqual(response.json()['history'], [
            {'generation': number, 'best_delay': None, 'best_energy': None}
            for number in (1, 2)
        ])

    async def test_invalid_input_is_rejected(self):
        cases = (
            {'algorithm': 'other'},
            {'generations': 201},
            {'pop_size': '20'},
            {'workload': {'tasks': [{'size': 5}]}},
            {'workload': {'tasks': [], 'cloud_nodes': [{'cpu': 0}]}},
        )
        for payload in cases:
            with self.subTest(payload=payload):
                response = await self.client.post('/optimize', json=payload)
                self.assertEqual(response.status_code, 422, response.text)
