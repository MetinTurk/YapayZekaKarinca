"""Gerçek Google kotası tüketmeden algoritma ve veri sınırlarının regresyon testleri."""
import json
import os
import tempfile
import unittest
from dataclasses import asdict
from itertools import permutations
from pathlib import Path
from unittest.mock import patch

import live_cache
from aco import ACOParameters, optimize_open_route, route_distance
from demo_data import demo_distance_matrix
from google_maps import DrivingRoute, build_distance_matrix, decode_polyline, read_api_key, validate_places


class ACOTests(unittest.TestCase):
    def test_small_directed_optimum(self):
        matrix = [[0, 2, 5, 6], [4, 0, 4, 2], [3, 6, 0, 4], [8, 5, 2, 0]]
        optimum = min(route_distance(route, matrix) for route in permutations(range(4)))
        result = optimize_open_route(matrix, ACOParameters(ants=12, iterations=30))
        self.assertEqual(result.distance_meters, optimum)
        self.assertEqual(len(set(result.route)), 4)

    def test_fifteen_stops_open_distance_history_and_seed(self):
        matrix = demo_distance_matrix()
        result = optimize_open_route(matrix)
        self.assertEqual(set(result.route), set(range(15)))
        self.assertEqual(result.distance_meters, route_distance(result.route, matrix))
        self.assertEqual(len(result.best_by_iteration), 100)
        self.assertTrue(all(a >= b for a, b in zip(result.best_by_iteration, result.best_by_iteration[1:])))
        self.assertEqual(result, optimize_open_route(matrix))

    def test_zero_distances_and_extreme_weights(self):
        for matrix in ([[0, 0], [0, 0]], [[0, 1], [2, 0]]):
            result = optimize_open_route(matrix, ACOParameters(alpha=1e308, beta=1e308, ants=2, iterations=2))
            self.assertEqual(len(result.route), 2)

    def test_invalid_matrices(self):
        for matrix in ([], [[0]], [[0, 1]], [[1, 2], [3, 0]], [[0, -1], [2, 0]],
                       [[0, float('nan')], [2, 0]], [[0, 'x'], [2, 0]], [[0, True], [2, 0]],
                       [[0, 1e308], [1e308, 0]], {'bad': 'matrix'}):
            with self.subTest(matrix=matrix), self.assertRaises(ValueError):
                optimize_open_route(matrix)

    def test_invalid_parameters(self):
        for changes in ({'alpha': -1}, {'beta': float('inf')}, {'evaporation': 1},
                        {'evaporation': float('nan')}, {'ants': 1.5}, {'iterations': 0}, {'seed': 'x'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                optimize_open_route([[0, 2], [3, 0]], ACOParameters(**changes))


class GoogleDataTests(unittest.TestCase):
    def elements(self):
        return [dict(originIndex=0, destinationIndex=1, condition='ROUTE_EXISTS', distanceMeters=20),
                dict(originIndex=1, destinationIndex=0, condition='ROUTE_EXISTS', distanceMeters=35)]

    def test_directed_response_and_proto_zero_indices(self):
        elements = self.elements()
        del elements[0]['originIndex']
        del elements[1]['destinationIndex']
        self.assertEqual(build_distance_matrix(['a', 'b'], elements), [[0, 20], [35, 0]])

    def test_invalid_matrix_response(self):
        for response in ({'error': 'denied'}, [], self.elements()[:1], self.elements() * 2,
                         [dict(self.elements()[0], distanceMeters=-1), self.elements()[1]],
                         [dict(self.elements()[0], originIndex=-1), self.elements()[1]],
                         [dict(self.elements()[0], status={'code': 7}), self.elements()[1]]):
            with self.subTest(response=response), self.assertRaises(ValueError):
                build_distance_matrix(['a', 'b'], response)

    def test_polyline_known_example(self):
        self.assertEqual(decode_polyline('_p~iF~ps|U_ulLnnqC_mqNvxq`@'),
                         [(38.5, -120.2), (40.7, -120.95), (43.252, -126.453)])

    def test_corrupt_polyline(self):
        for line in ('_', '\x00', '~~~~~~~~~~~~', None):
            with self.subTest(line=line), self.assertRaises(ValueError):
                decode_polyline(line)

    def test_route_totals(self):
        with self.assertRaises(ValueError):
            DrivingRoute(10, 60, (3, 4))
        with self.assertRaises(ValueError):
            DrivingRoute(10, -1, (10,))

    def test_places_validation(self):
        place = {'formattedAddress': 'İstanbul', 'location': {'latitude': 41, 'longitude': 29}}
        validate_places([place], 1)
        for places in ([], [{}], [dict(place, location={'latitude': 91, 'longitude': 29})]):
            with self.subTest(places=places), self.assertRaises(ValueError):
                validate_places(places, 1)

    def test_environment_precedes_file_aliases(self):
        with patch.dict(os.environ, {'GOOGLE_MAPS_API_KEY': '', 'api_key': 'environment-key'}), \
             patch.object(Path, 'is_file', return_value=True), \
             patch.object(Path, 'read_text', return_value='GOOGLE_MAPS_API_KEY=file-key'):
            self.assertEqual(read_api_key(), 'environment-key')


class CacheTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.cache_patch = patch.object(live_cache, 'CACHE_PATH', Path(self.folder.name) / 'cache.json')
        self.cache_patch.start()
        self.addCleanup(self.cache_patch.stop)
        self.ids = ['a', 'b']

    def test_cache_reuses_matrix_without_network(self):
        live_cache.save(self.ids, matrix=[[0, 3], [7, 0]])
        with patch.object(live_cache, 'fetch_matrix_elements') as request:
            self.assertEqual(live_cache.ensure_matrix(self.ids, ''), [[0, 3], [7, 0]])
            request.assert_not_called()
        self.assertEqual(live_cache.load(['b', 'a']), {})

    def test_raw_error_retained_without_repeating_request(self):
        with patch.object(live_cache, 'fetch_matrix_elements', return_value=[]) as request:
            for _ in range(2):
                with self.assertRaises(ValueError):
                    live_cache.ensure_matrix(self.ids, 'test')
            request.assert_called_once()
        self.assertIn('matrix_elements', live_cache.load(self.ids))

    def test_corrupt_cache_fields_ignored(self):
        live_cache.CACHE_PATH.write_text('{bad json', encoding='utf-8')
        self.assertEqual(live_cache.load(self.ids), {})
        live_cache.save(self.ids, matrix=[[0, 1], [2, 4]], places=[{}], routes=[])
        data = live_cache.load(self.ids)
        self.assertNotIn('matrix', data)
        self.assertNotIn('places', data)
        self.assertNotIn('routes', data)

    def test_route_read_does_not_mutate_and_rejects_wrong_leg_count(self):
        route = DrivingRoute(5, 20, (5,))
        live_cache.save_route(self.ids, self.ids, route)
        data = live_cache.load(self.ids)
        before = json.dumps(data)
        self.assertEqual(live_cache.get_route(data, self.ids), route)
        self.assertEqual(json.dumps(data), before)
        data['routes']['a,b'] = asdict(DrivingRoute(5, 20, (2, 3)))
        self.assertIsNone(live_cache.get_route(data, self.ids))

    def test_atomic_write_preserves_previous_cache_on_failure(self):
        live_cache.save(self.ids, matrix=[[0, 3], [7, 0]])
        with self.assertRaises(ValueError):
            live_cache.save(self.ids, broken=float('nan'))
        self.assertIn('matrix', live_cache.load(self.ids))
        self.assertEqual(len(list(Path(self.folder.name).iterdir())), 1)


if __name__ == '__main__':
    unittest.main()
