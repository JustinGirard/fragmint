#!/usr/bin/env python3
"""Inspect actual wheel / npm tarball / NuGet package entries, fail on omissions/secrets.
Usage: python tools/inspect_packages.py {python,typescript,javascript,dotnet} archive
"""
from __future__ import annotations
import argparse
from pathlib import Path
import tarfile
import zipfile

REQUIRED = {
    'python': ('fragmint/__init__.py', 'fragmint/client/client.py',
               'fragmint/server/commands.py', 'fragmint/server/host.py'),
    'typescript': ('package/dist/client/index.js', 'package/dist/client/index.d.ts',
                   'package/dist/server/index.js', 'package/dist/server/index.d.ts',
                   'package/package.json', 'package/examples/index.html'),
    'javascript': ('package/src/index.js', 'package/src/client/client.js',
                   'package/src/server/host.js', 'package/package.json',
                   'package/examples/index.html'),
    'dotnet': ('lib/net8.0/Fragmint.dll',),
}


def inspect(kind: str, archive: Path) -> list[str]:
    if kind in ('python', 'dotnet'):
        with zipfile.ZipFile(archive) as f:
            names = [name for name in f.namelist() if not name.endswith('/')]
    else:
        with tarfile.open(archive, 'r:gz') as f:
            names = [member.name.removeprefix('./') for member in f.getmembers() if member.isfile()]
    for item in REQUIRED[kind]:
        if item not in names:
            raise ValueError(f'{kind}: missing package entry {item}')
    for name in names:
        base = Path(name).name.lower()
        if base == '.env' or base.startswith('.env.') or base.endswith(('.pem', '.key', '.p12')) or base == 'id_rsa':
            raise ValueError(f'potential secret packaged: {name}')
        if any(part in ('node_modules', '__pycache__', '.git', '.venv') for part in Path(name).parts):
            raise ValueError(f'build/runtime cache packaged: {name}')
    return names


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=REQUIRED.keys())
    parser.add_argument('archive', type=Path)
    args = parser.parse_args()
    names = inspect(args.kind, args.archive)
    print(f'{args.kind}: PASS ({len(names)} package entries; required exports present; no obvious secrets)')


if __name__ == '__main__':
    main()
