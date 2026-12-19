import threading
import time
import unittest

from services.cache import StateCache


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class StateCacheTests(unittest.TestCase):
    def test_builds_once_then_serves_from_cache(self):
        cache, calls = StateCache(ttl=10), []
        build = lambda: calls.append(1) or 'v'
        self.assertEqual(cache.get('k', build), 'v')
        self.assertEqual(cache.get('k', build), 'v')
        self.assertEqual(len(calls), 1)

    def test_invalidate_forces_a_rebuild(self):
        cache, calls = StateCache(ttl=10), []
        build = lambda: calls.append(1) or len(calls)
        self.assertEqual(cache.get('k', build), 1)
        cache.invalidate()
        self.assertEqual(cache.get('k', build), 2)

    def test_entries_expire_after_the_ttl(self):
        clock = FakeClock()
        cache, calls = StateCache(ttl=5, clock=clock), []
        build = lambda: calls.append(1) or len(calls)
        cache.get('k', build)
        clock.now = 4.9
        cache.get('k', build)
        self.assertEqual(len(calls), 1)
        clock.now = 5.1
        self.assertEqual(cache.get('k', build), 2)

    def test_falsy_values_are_cached_too(self):
        cache, calls = StateCache(ttl=10), []
        build = lambda: calls.append(1) or {}
        cache.get('k', build)
        cache.get('k', build)
        self.assertEqual(len(calls), 1)

    def test_a_failed_build_is_not_cached(self):
        cache = StateCache(ttl=10)

        def boom():
            raise RuntimeError('db down')
        with self.assertRaises(RuntimeError):
            cache.get('k', boom)
        self.assertEqual(cache.get('k', lambda: 'ok'), 'ok')

    def test_many_callers_at_once_share_one_build(self):
        cache, calls, results = StateCache(ttl=10), [], []

        def slow():
            calls.append(1)
            time.sleep(0.05)
            return 'v'
        threads = [threading.Thread(target=lambda: results.append(cache.get('k', slow))) for _ in range(12)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(len(calls), 1)
        self.assertEqual(results, ['v'] * 12)

    def test_a_build_that_started_before_an_invalidate_is_not_stored(self):
        """A sale landing while a snapshot is being built must not leave the old snapshot behind."""
        cache = StateCache(ttl=10)

        def build_overtaken_by_a_sale():
            cache.invalidate()
            return 'old'
        self.assertEqual(cache.get('k', build_overtaken_by_a_sale), 'old')
        self.assertEqual(cache.get('k', lambda: 'new'), 'new')


if __name__ == '__main__':
    unittest.main()
