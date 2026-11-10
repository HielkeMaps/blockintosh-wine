#!/usr/bin/env python3
"""Installs Mullion and VKD3D-Proton-MacOS graphics into Blockintosh Wine's development engines.

For each engine (arm64 FEX: Blockintosh Wine.app; x86_64: Blockintosh Wine x86_64.app) the graphics files are
replaced, the sealed record's graphicsSHA256 is refreshed for them (and the Mullion/VKD3D fields set), the app is
re-signed with the Developer ID (identifier, entitlements and requirements preserved) and deep-verified, then the
engine's install receipt and BedrockOnMacOS's sources.lock.json take the new record's hash, as the launcher's
require_integration() checks them.

  update-blockintosh-engines.py --vkd3d-arm64 DIR --vkd3d-x86_64 DIR --moltenvk DIR --mullion-commit SHA \
      --vkd3d-commit SHA --vkd3d-version 5.4

With --app PATH (and --arch arm64 or x86_64), one Blockintosh Wine app is updated in place instead (a release being
built): the same graphics files, record and signature, without an engine's receipt or the lock.

The environment names the rest: BOM_BEDROCK (a BedrockOnMacOS checkout, for the engines; default ../BedrockOnMacOS),
BOM_MULLION (a Mullion checkout with build-arm64ec and build-x86mac-win64 built) and BOM_SIGN_IDENTITY (the Developer
ID Application identity to sign with).
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

BEDROCK = Path(os.environ.get('BOM_BEDROCK', '../BedrockOnMacOS'))
ENGINES = BEDROCK / 'artifacts/runtime/engines'
MULLION = Path(os.environ.get('BOM_MULLION', '../mullion'))
IDENTITY = os.environ.get('BOM_SIGN_IDENTITY', '')
WINEBUILD = Path.home() / '.metalsharp/runtime/MetalSharp-Wine.app/Contents/bin/winebuild'
MULLION_DLLS = [('d3d10/d3d10core.dll', 'd3d10core.dll'), ('d3d11/d3d11.dll', 'd3d11.dll'), ('d3d12/d3d12.dll', 'd3d12.dll'),
                ('d3d12/d3d12core.dll', 'd3d12core.dll'), ('dxgi/dxgi.dll', 'dxgi.dll'),
                ('winemetal/winemetal.dll', 'winemetal.dll'), ('nvngx/nvngx.dll', 'nvngx.dll')]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(*command):
    subprocess.run([str(part) for part in command], check=True)


def put(source, target, changed, contents):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        target.chmod(target.stat().st_mode | 0o200)
    temporary = target.with_name('.' + target.name + '.new')
    shutil.copy2(source, temporary)
    temporary.replace(target)
    changed.append(target.relative_to(contents).as_posix())


def builtin(path):
    """A DLL the loader takes from a lane's directory only as a builtin."""
    if b'Wine builtin DLL' not in Path(path).read_bytes()[:128]:
        run(WINEBUILD, '--builtin', path)


def update_arm64(contents, args, changed):
    build = MULLION / 'build-arm64ec/src'
    lib = contents / 'lib'
    for source, name in MULLION_DLLS:
        put(build / source, lib / 'mullion/aarch64-windows' / name, changed, contents)
    put(build / 'winemetal/winemetal.dll', lib / 'wine/aarch64-windows/winemetal.dll', changed, contents)
    put(build / 'nvapi/nvapi64.dll', lib / 'wine/aarch64-windows/nvapi64.dll', changed, contents)
    for target in (lib / 'mullion/aarch64-unix/winemetal.so', lib / 'wine/aarch64-unix/winemetal.so'):
        put(build / 'winemetal/unix/winemetal.so', target, changed, contents)
    (lib / 'mullion/VERSION').write_text('Mullion %s\n' % args.mullion_commit[:8])
    changed.append('lib/mullion/VERSION')
    # VKD3D-Proton's lane: its ARM64X D3D12 and NGX/NVAPI, DXVK's x86_64 DXGI and D3D10/11
    package = args.vkd3d_arm64
    lane = lib / 'vkd3d-proton/x86_64-windows'
    for folder in ('aarch64-windows', 'x86_64-windows'):
        for dll in sorted((package / folder).glob('*.dll')):
            put(dll, lane / dll.name, changed, contents)
            builtin(lane / dll.name)
    put(args.moltenvk / 'libMoltenVK.dylib', lib / 'libMoltenVK.dylib.universal', [], contents)
    run('lipo', '-thin', 'arm64', lib / 'libMoltenVK.dylib.universal', '-output', lib / 'libMoltenVK.dylib')
    (lib / 'libMoltenVK.dylib.universal').unlink()
    changed.append('lib/libMoltenVK.dylib')
    for name in ('libmetalirconverter.dylib', 'libdxbcconverter.dylib'):
        if (args.moltenvk / name).exists():
            put(args.moltenvk / name, lib / name, changed, contents)
    (lib / 'vkd3d-proton/VERSION').write_text('VKD3D-Proton macOS %s (%s)\n' % (args.vkd3d_version, args.vkd3d_commit[:7]))
    changed.append('lib/vkd3d-proton/VERSION')
    for dylib in ('libMoltenVK.dylib', 'libmetalirconverter.dylib', 'libdxbcconverter.dylib'):
        if (lib / dylib).exists():
            run('codesign', '--force', '--sign', IDENTITY, '--options', 'runtime', '--timestamp', lib / dylib)
    for so in (lib / 'mullion/aarch64-unix/winemetal.so', lib / 'wine/aarch64-unix/winemetal.so'):
        run('codesign', '--force', '--sign', IDENTITY, '--options', 'runtime', '--timestamp', so)


def update_x86_64(contents, args, changed):
    build = MULLION / 'build-x86mac-win64/src'
    lib = contents / 'lib'
    for source, name in MULLION_DLLS + [('nvapi/nvapi64.dll', 'nvapi64.dll')]:
        put(build / source, lib / 'dxmt/x86_64-windows' / name, changed, contents)
    put(build / 'winemetal/unix/winemetal.so', lib / 'dxmt/x86_64-unix/winemetal.so', changed, contents)
    (lib / 'dxmt/VERSION').write_text('Mullion %s (x86_64)\n' % args.mullion_commit[:8])
    changed.append('lib/dxmt/VERSION')
    # VKD3D-Proton's lane, as the runtime stages it from the app (share/metalsharp/vkd3d)
    package = args.vkd3d_x86_64
    lane = contents / 'share/metalsharp/vkd3d/vkd3d-proton/x86_64-windows'
    for dll in sorted((package / 'x86_64-windows').glob('*.dll')):
        put(dll, lane / dll.name, changed, contents)
        builtin(lane / dll.name)
    sums = contents / 'share/metalsharp/vkd3d/vkd3d-proton/SHA256SUMS'
    if sums.exists():
        sums.chmod(sums.stat().st_mode | 0o200)
        sums.write_text(''.join('%s  x86_64-windows/%s\n' % (sha(dll), dll.name) for dll in sorted(lane.glob('*.dll'))))
        changed.append(sums.relative_to(contents).as_posix())
    target = lib / 'wine/x86_64-unix/libMoltenVK.1.dylib'
    put(args.moltenvk / 'libMoltenVK.dylib', lib / 'wine/x86_64-unix/libMoltenVK.universal', [], contents)
    run('lipo', '-thin', 'x86_64', lib / 'wine/x86_64-unix/libMoltenVK.universal', '-output', target)
    (lib / 'wine/x86_64-unix/libMoltenVK.universal').unlink()
    changed.append(target.relative_to(contents).as_posix())
    vkmt = lib / 'moltenvk-vkmt'
    for name in ('libMoltenVK.1.dylib', 'libMoltenVK.dylib'):
        entry = vkmt / name
        if entry.is_file() and not entry.is_symlink():
            put(target, entry, changed, contents)
    for name in ('libmetalirconverter.dylib', 'libdxbcconverter.dylib'):
        entry = vkmt / name
        if (args.moltenvk / name).exists() and entry.is_file() and not entry.is_symlink():
            put(args.moltenvk / name, entry, changed, contents)


def update_app(app, architecture, args):
    """The graphics files, the record's graphicsSHA256 and Mullion/VKD3D fields, and the signature, of one app;
    the record's hash."""
    contents = Path(app) / 'Contents'
    run('chmod', '-R', 'u+w', app)
    changed = []
    (update_arm64 if architecture == 'arm64' else update_x86_64)(contents, args, changed)
    record_path = contents / 'Resources/.blockintosh-runtime.json'
    record = json.loads(record_path.read_text())
    graphics = record.setdefault('graphicsSHA256', {})
    for relative in sorted(set(changed) | set(graphics)):
        path = contents / relative
        if path.is_file():
            graphics[relative] = sha(path)
    record.update(mullionCommit=args.mullion_commit, vkd3dCommit=args.vkd3d_commit, vkd3dVersion=args.vkd3d_version)
    record_path.write_text(json.dumps(record, indent=2) + '\n')
    run('codesign', '--force', '--sign', IDENTITY, '--options', 'runtime', '--timestamp',
        '--preserve-metadata=identifier,entitlements,requirements,flags', app)
    run('codesign', '--verify', '--deep', '--strict', app)
    print('%s: %d graphics files' % (architecture, len(changed)))
    return sha(record_path)


def update_engine(architecture, args):
    folder = ENGINES / ('blockintosh-wine-%s-%s' % (args.engine_version, architecture))
    app = folder / ('Blockintosh Wine.app' if architecture == 'arm64' else 'Blockintosh Wine x86_64.app')
    digest = update_app(app, architecture, args)
    receipt_path = folder / '.blockintosh-install.json'
    receipt = json.loads(receipt_path.read_text())
    receipt['recordSHA256'] = digest
    receipt_path.write_text(json.dumps(receipt) + '\n')
    lock_path = BEDROCK / 'sources.lock.json'
    lock = json.loads(lock_path.read_text())
    lock['metalsharp_blockintosh' + ('_x86_64' if architecture == 'x86_64' else '')]['recordSHA256'] = digest
    lock_path.write_text(json.dumps(lock, indent=2) + '\n')
    print('%s: record %s' % (architecture, digest))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('vkd3d-arm64', 'vkd3d-x86_64', 'moltenvk'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--mullion-commit', required=True)
    parser.add_argument('--vkd3d-commit', required=True)
    parser.add_argument('--vkd3d-version', required=True)
    parser.add_argument('--arch', choices=('arm64', 'x86_64', 'both'), default='both')
    parser.add_argument('--engine-version', default='3.0', help='The installed engines to update (blockintosh-wine-<version>-<arch>)')
    parser.add_argument('--app', type=Path, help='Update this one app in place (needs --arch arm64 or x86_64)')
    args = parser.parse_args()
    if not IDENTITY:
        parser.error('BOM_SIGN_IDENTITY must name the Developer ID Application identity to sign with.')
    if args.app:
        if args.arch == 'both':
            parser.error('--app needs --arch arm64 or x86_64')
        print('record', update_app(args.app, args.arch, args))
    else:
        for architecture in (('arm64', 'x86_64') if args.arch == 'both' else (args.arch,)):
            update_engine(architecture, args)
