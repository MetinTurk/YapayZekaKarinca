"""Streamlit ekran akışları; Google çağrıları test verisiyle taklit edilir."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from streamlit.testing.v1 import AppTest

import live_cache
import main
from demo_data import demo_distance_matrix
from google_maps import DrivingRoute


class UITests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        cache_patch = patch.object(live_cache, 'CACHE_PATH', Path(folder.name) / 'live.json')
        cache_patch.start()
        self.addCleanup(cache_patch.stop)
        key_patch = patch('google_maps.read_api_key', return_value='test-only')
        key_patch.start()
        self.addCleanup(key_patch.stop)

    def app(self):
        return AppTest.from_file(str(main.ROOT / 'main.py'), default_timeout=30).run()

    def assert_clean(self, app):
        self.assertEqual([error.message for error in app.exception], [])

    def test_demo_parameter_change_and_source_switch(self):
        app = self.app()
        self.assert_clean(app)
        self.assertEqual(app.metric[0].value, '17,70 km')
        app.number_input[0].set_value(1)
        app.number_input[1].set_value(1)
        app.button[0].click().run()
        self.assert_clean(app)
        self.assertTrue(any('1 karınca · 1 iterasyon' in item.value for item in app.caption))
        app.radio[0].set_value(main.LIVE).run()
        self.assert_clean(app)
        self.assertEqual(len(app.metric), 0)

    def test_missing_key_disables_live_submit(self):
        with patch('google_maps.read_api_key', return_value=''):
            app = self.app()
            app.radio[0].set_value(main.LIVE).run()
            self.assertTrue(app.button[0].disabled)
            self.assertTrue(app.warning)
            self.assert_clean(app)

    def prepare_live_cache(self):
        places = [{'formattedAddress': f'Test adresi {i}', 'location': {'latitude': 41 + i / 10000, 'longitude': 29}} for i in range(15)]
        matrix = demo_distance_matrix()
        live_cache.save(main.PLACE_IDS, places=places, matrix=matrix)
        return matrix

    def test_live_cached_run_and_route_failure(self):
        self.prepare_live_cache()
        app = self.app()
        app.radio[0].set_value(main.LIVE).run()
        with patch('google_maps.compute_ordered_route', side_effect=HTTPError('https://example.test', 403, 'Forbidden', {}, None)):
            app.button[0].click().run()
        self.assert_clean(app)
        self.assertEqual(app.metric[0].value, '17,70 km')
        self.assertTrue(any('HTTP 403' in item.value for item in app.warning))
        self.assertTrue(any('Kesikli' in item.value for item in app.warning))

    def test_live_route_success_and_matrix_failure_drops_stale_result(self):
        matrix = self.prepare_live_cache()
        route = main.optimize_open_route(matrix).route
        legs = tuple(matrix[a][b] for a, b in zip(route, route[1:]))
        app = self.app()
        app.radio[0].set_value(main.LIVE).run()
        with patch('google_maps.compute_ordered_route', return_value=DrivingRoute(sum(legs), 3600, legs, '_p~iF~ps|U_ulLnnqC_mqNvxq`@')):
            app.button[0].click().run()
        self.assert_clean(app)
        self.assertEqual(app.metric[1].value, '1 sa 0 dk')
        with patch('live_cache.ensure_matrix', side_effect=ValueError('Matris alınamadı.')):
            app.button[0].click().run()
        self.assert_clean(app)
        self.assertTrue(app.error)
        self.assertEqual(len(app.metric), 0)


if __name__ == '__main__':
    unittest.main()
