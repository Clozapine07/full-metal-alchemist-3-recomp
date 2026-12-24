"""Read-only checks before configuring or rebuilding the local CMake target.

Defaults to the R5900 build; pass --build-dir and --generated-dir for other builds.
Does not run CMake, modify caches, or read generated source contents.
"""
import argparse
import json
import os
from pathlib import Path


def read_cache(path):
    entries = {}
    with path.open(encoding='utf-8-sig', errors='replace') as stream:
        for line in stream:
            line = line.rstrip('\r\n')
            if not line or line.startswith(('#', '//')):
                continue
            key_type, sep, value = line.partition('=')
            key, colon, _ = key_type.partition(':')
            if sep and colon:
                entries[key] = value
    return entries


def resolve(root, path):
    return (root / path).resolve()


def same_path(a, b):
    return os.path.normcase(str(Path(a).resolve())) == os.path.normcase(str(Path(b).resolve()))


def check(root, build_dir, generated_dir):
    root = Path(root).resolve()
    build = resolve(root, build_dir)
    generated = resolve(root, generated_dir)
    findings = []

    def add(level, message):
        findings.append(dict(level=level, message=message))

    for path in (root / 'CMakeLists.txt', root / 'ps2recomp' / 'CMakeLists.txt',
                 generated / 'register_functions.cpp', generated / 'ps2_recompiled_functions.h',
                 generated / 'ps2_recompiled_stubs.h'):
        if not path.is_file():
            add('error', f'Required file missing: {path}')
    if build == root or build == generated:
        add('error', 'Build directory must differ from the source and generated directories.')
    if build.exists() and not build.is_dir():
        add('error', f'Build path is not a directory: {build}')
    cache_path = build / 'CMakeCache.txt'
    if cache_path.is_file():
        try:
            cache = read_cache(cache_path)
        except OSError as exc:
            add('error', f'Cannot read cache: {exc}')
        else:
            for key, expected in (('CMAKE_HOME_DIRECTORY', root), ('FMA3_RECOMP_DIR', generated)):
                actual = cache.get(key)
                if not actual or not Path(actual).is_absolute() or not same_path(actual, expected):
                    add('error', f'{key}: cache={actual!r}, expected={str(expected)!r}; use a separate build directory.')
            for key, expected in (('CMAKE_GENERATOR', 'Ninja'), ('CMAKE_BUILD_TYPE', 'RelWithDebInfo')):
                actual = cache.get(key)
                if actual != expected:
                    add('error', f'{key}: cache={actual!r}, expected={expected!r}')
            ninja = cache.get('CMAKE_MAKE_PROGRAM')
            if not ninja or not Path(ninja).is_file():
                add('error', f'Cached Ninja executable unavailable: {ninja!r}')
            if not any(f['level'] == 'error' for f in findings):
                add('info', 'Cache paths and build settings match the requested target.')
    else:
        add('info', f'No cache at {cache_path}; a first-time configure is required.')
    return dict(root=str(root), build=str(build), generated=str(generated),
                ok=not any(f['level'] == 'error' for f in findings), findings=findings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument('--build-dir', type=Path, default=Path('build/game_r5900'))
    parser.add_argument('--generated-dir', type=Path, default=Path('recomp_out_r5900'))
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    try:
        result = check(args.root, args.build_dir, args.generated_dir)
    except OSError as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for key in ('root', 'build', 'generated'):
            print(f'{key}: {result[key]}')
        for finding in result['findings']:
            print(f"{finding['level'].upper()}: {finding['message']}")
        print('PREFLIGHT_OK' if result['ok'] else 'PREFLIGHT_FAILED')
    return 0 if result['ok'] else 2


if __name__ == '__main__':
    raise SystemExit(main())

