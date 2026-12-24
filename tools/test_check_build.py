import tempfile
import unittest
from pathlib import Path
from check_build import check


class CheckBuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'project with spaces'
        self.generated = self.root / 'generated'
        self.build = self.root / 'build'
        self.ninja = self.root / 'ninja.exe'
        for f in (self.root / 'CMakeLists.txt', self.root / 'ps2recomp/CMakeLists.txt',
                  self.generated / 'register_functions.cpp', self.generated / 'ps2_recompiled_functions.h',
                  self.generated / 'ps2_recompiled_stubs.h', self.ninja):
            f.parent.mkdir(parents=True, exist_ok=True)
            f.touch()

    def write_cache(self, **overrides):
        cache = dict(CMAKE_HOME_DIRECTORY=str(self.root), FMA3_RECOMP_DIR=str(self.generated),
                     CMAKE_GENERATOR='Ninja', CMAKE_BUILD_TYPE='RelWithDebInfo', CMAKE_MAKE_PROGRAM=str(self.ninja))
        cache.update(overrides)
        self.build.mkdir(exist_ok=True)
        (self.build / 'CMakeCache.txt').write_text('\n'.join(f'{key}:STRING={value}' for key, value in cache.items()), encoding='utf-8')

    def result(self):
        return check(self.root, 'build', 'generated')

    def test_fresh_build(self):
        self.assertTrue(self.result()['ok'])
        self.assertFalse(self.build.exists())

    def test_matching_cache(self):
        self.write_cache()
        self.assertTrue(self.result()['ok'])

    def test_stale_cache(self):
        self.write_cache(CMAKE_HOME_DIRECTORY=str(self.root / 'other'), CMAKE_GENERATOR='Other')
        result = self.result()
        self.assertFalse(result['ok'])
        self.assertEqual(sum(f['level'] == 'error' for f in result['findings']), 2)

    def test_missing_file(self):
        (self.generated / 'register_functions.cpp').unlink()
        self.assertFalse(self.result()['ok'])

    def test_missing_cached_ninja(self):
        self.write_cache()
        self.ninja.unlink()
        self.assertFalse(self.result()['ok'])

    def test_overlapping_paths(self):
        self.assertFalse(check(self.root, 'generated', 'generated')['ok'])


if __name__ == '__main__':
    unittest.main()

