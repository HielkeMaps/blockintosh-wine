#!/usr/bin/env python3
"""Build Blockintosh Wine.app: Blockintosh's patched MetalSharp Wine 5.0, cut down to what
Minecraft Bedrock needs (WineMetalGL, VKD3D-Proton and Mullion, each with its NGX/NVAPI and
MetalFX pieces), stripped of debug info, with the Blockintosh icon, signed locally.

Input is the integrated stage: the verified metalsharp-wine-5.0-arm64 release with Blockintosh's
ntdll.so and winemac.so (patches/metalsharp5 in BedrockOnMacOS) built from Wine fd0fa901 and
swapped in, as BedrockOnMacOS/scripts/build-metalsharp5-runtime.py does. Its ntdll.so also has
patches/0001-default-vkd3d-feature-level-12_2.patch: VKD3D-Proton reports feature level 12_2 by default
(MoltenVK's experimental ray tracing on, VKD3D_FEATURE_LEVEL=12_2), unless the environment says otherwise.

The app follows MetalSharp-Wine's scripts/sign-app.sh: Mach-O tools in Contents/MacOS (bin links
there), the inner loader in its own wine.app, and the bundle ID com.metalsharp.wine, because the
cross-architecture entitlement FEX needs is granted only through the MetalSharp Wine
provisioning profile, which is tied to that ID.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FEX_ROOT = Path('/Volumes/AverySSD/MetalSharp-Wine-Arm64-FEX')
STRIP = FEX_ROOT / 'toolchain/llvm-mingw-20261020-release-orig/bin/llvm-strip'
BUNDLE_ID = 'com.metalsharp.wine'
NAME = 'Blockintosh Wine'
ICON = 'Blockintosh-Wine'

# Removed outright. Everything here is either for other programs (Steam, .NET, web pages,
# launchers), for building Windows code, or documentation. The 32-bit side (i386-windows, with
# Mullion's and WineMetalGL's) stays: wineboot sets up syswow64 and runs 32-bit helpers.
REMOVE = [
    'include',                                   # C headers for building against Wine
    'share/man', 'share/doc',
    'share/wine/mono',                           # .NET; Minecraft disables mscoree
    'share/wine/gecko',                          # web pages (mshtml); Minecraft disables mshtml
    # share/wine/shadercompilers stays: MetalSharp's wine.inf copies Microsoft's d3dcompiler_47,
    # dxcompiler and dxil into every new prefix (prefix setup hangs without them), and D3D12 games
    # compile shaders with them at runtime, ray tracing ones included.
    # share/metalsharp: MetalSharp's app assets, redistributables and Steam/CEF tools go; its
    # assets/wine/etc stays (KEEP_IN_METALSHARP_SHARE).
    'lib/wfdxcompat',                            # launcher compatibility shim (Rockstar, Battle.net)
    'lib/wine/aarch64-windows/lsteamclient.dll',  # Steam client bridge
    'lib/wine/aarch64-unix/lsteamclient.so',
]
# Wine's ntdll reads winemac.conf from here, and Mullion's mullion.conf sits beside it.
KEEP_IN_METALSHARP_SHARE = 'assets/wine/etc'
# The lanes' settings files for DLSS, ray tracing and MetalFX experiments: VKD3D-Proton's vkd3d.conf
# and its DXGI/D3D11 side's dxvk.conf (the MetalSharp VKD3D-Proton-MacOS install files), put next
# to mullion.conf.
LANE_CONFIGS = ['vkd3d.conf', 'dxvk.conf']
LANE_CONFIG_SOURCE = Path('/Volumes/AverySSD/MetalSharp-Wine-Arm64-FEX/src/vkd3d-proton/install')
# DXVK isn't a lane here, but MetalSharp's loader only offers VKD3D when DXVK's d3d11.dll is
# installed, and Blockintosh's launcher checks its dxgi.dll and d3d11.dll too. Its NGX core and
# NVAPI stay for DLSS experiments.
DXVK_KEEP = {'LICENSE', 'LICENSE.dxbc-spirv', 'VERSION', 'x86_64-windows/d3d11.dll', 'x86_64-windows/dxgi.dll',
             'x86_64-windows/nvngx.dll', 'x86_64-windows/nvapi64.dll'}
# Only the launcher and wineserver are needed from bin; the rest build or inspect Windows code.
BIN_KEEP = {'wine-launcher', 'wineserver'}


def run(*args, **kw):
    return subprocess.run(args, check=True, **kw)


def size(path):
    return int(subprocess.check_output(['du', '-sk', str(path)]).split()[0]) * 1024


def human(n):
    return f'{n / 1048576:.0f} MB' if n < 1 << 30 else f'{n / (1 << 30):.2f} GB'


def is_pe(path):
    try:
        with open(path, 'rb') as f:
            return f.read(2) == b'MZ'
    except OSError:
        return False


def is_macho(path):
    if path.is_symlink() or not path.is_file():
        return False
    with open(path, 'rb') as f:
        magic = f.read(4)
    return magic in (b'\xcf\xfa\xed\xfe', b'\xfe\xed\xfa\xcf', b'\xca\xfe\xba\xbe', b'\xbe\xba\xfe\xca')


def apple_signed(path):
    out = subprocess.run(['codesign', '-dv', '--verbose=2', str(path)], capture_output=True, text=True).stderr
    return 'Authority=Software Signing' in out.splitlines()


def authenticode_signed(data):
    """Whether a PE carries an Authenticode signature (a security directory entry). Its certificate
    table is appended at the end of the file, which strip drops, and its digest covers the sections, so
    a signed file is left as it is: the NGX cores (nvngx.dll), whose signature DLSS games' NGX loader checks."""
    import struct
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    magic = struct.unpack_from('<H', data, pe + 24)[0]
    directory = pe + 24 + (112 if magic == 0x20b else 96) + 4 * 8
    return len(data) >= directory + 8 and struct.unpack_from('<II', data, directory)[1] > 0


def strip_pe(root):
    """Drop DWARF debug sections. Code, data, resources, the ARM64X metadata and Wine's builtin
    stamp are left byte for byte (checked for every file); signed files are not stripped."""
    count = 0
    for path in sorted(root.rglob('*')):
        if path.is_symlink() or not path.is_file() or not is_pe(path):
            continue
        before = path.read_bytes()
        if authenticode_signed(before):
            continue
        stamp = before[64:80]
        out = path.with_name(path.name + '.stripped')
        run(str(STRIP), '--strip-debug', '-o', str(out), str(path))
        after = out.read_bytes()
        if after[64:80] != stamp:
            out.unlink()
            raise RuntimeError('strip changed the DOS stub of ' + str(path))
        if len(after) < len(before):
            out.replace(path)
            count += 1
        else:
            out.unlink()
    return count


def dylib_closure(root):
    """lib/*.dylib reachable from what stays: linked (otool -L) or loaded by name (dlopen strings,
    the MoltenVK ICD manifest)."""
    lib = root / 'lib'
    dylibs = {p.name: p for p in lib.glob('*.dylib')}
    resolve = lambda name: dylibs[name].resolve().name if name in dylibs else None
    roots = [p for p in root.rglob('*') if is_macho(p) and p.parent != lib]
    roots += [root / 'share/vulkan/icd.d/MoltenVK_icd.json']
    keep, queue = set(), list(roots)
    names = sorted(dylibs, key=len, reverse=True)
    while queue:
        path = queue.pop()
        data = path.read_bytes()
        for name in names:
            if name.encode() in data:
                target = resolve(name)
                for candidate in {name, target}:
                    if candidate and candidate not in keep:
                        keep.add(candidate)
                        queue.append(dylibs[candidate].resolve())
    return dylibs, keep


def strip_macho(root):
    """Debug symbols off native code (strip -S); Apple-signed libraries are left alone."""
    count = 0
    for path in sorted(root.rglob('*')):
        if is_macho(path) and not apple_signed(path):
            before = path.stat().st_size
            run('strip', '-S', str(path), stderr=subprocess.DEVNULL)
            count += path.stat().st_size < before
    return count


def make_icns(png, resources):
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / (ICON + '.iconset')
        iconset.mkdir()
        for px in (16, 32, 128, 256, 512):
            for scale in (1, 2):
                out = iconset / (f'icon_{px}x{px}' + ('@2x' if scale == 2 else '') + '.png')
                run('sips', '-z', str(px * scale), str(px * scale), str(png), '--out', str(out),
                    stdout=subprocess.DEVNULL)
        run('iconutil', '-c', 'icns', str(iconset), '-o', str(resources / (ICON + '.icns')))


def info_plist(path, executable, version):
    with open(path, 'wb') as f:
        plistlib.dump({
            'CFBundleIdentifier': BUNDLE_ID, 'CFBundleExecutable': executable,
            'CFBundleIconFile': ICON, 'CFBundleName': NAME, 'CFBundleDisplayName': NAME,
            'CFBundlePackageType': 'APPL', 'CFBundleShortVersionString': version,
            'CFBundleVersion': version, 'LSMinimumSystemVersion': '15.0',
            'CFBundleGetInfoString': f'{NAME} {version} (Wine 11.20, arm64, FEX; based on MetalSharp Wine 5.0)',
            'LSApplicationCategoryType': 'public.app-category.games',
        }, f)


def entitlements(path, team):
    # allow-dyld-environment-variables: under the hardened runtime macOS otherwise drops DYLD_INSERT_LIBRARIES,
    # which Blockintosh uses to give the game its Metal frame-pacing and attachment helpers.
    ents = {k: True for k in ('com.apple.security.cs.allow-jit',
                              'com.apple.security.cs.allow-unsigned-executable-memory',
                              'com.apple.security.cs.disable-executable-page-protection',
                              'com.apple.security.cs.disable-library-validation',
                              'com.apple.security.cs.allow-dyld-environment-variables')}
    if team:
        ents.update({'com.apple.application-identifier': f'{team}.{BUNDLE_ID}',
                     'com.apple.developer.team-identifier': team,
                     'com.apple.developer.cross-architecture-support': True})
    with open(path, 'wb') as f:
        plistlib.dump(ents, f)


def sign(app, identity, profile, before_seal=None):
    """Inside out: every library and helper, then before_seal() (records that hash signed files), then the
    two loaders and the app, whose seal covers what before_seal wrote."""
    team = None
    if profile:
        decoded = plistlib.loads(subprocess.check_output(['security', 'cms', '-D', '-i', str(profile)]))
        appid = decoded['Entitlements']['com.apple.application-identifier']
        if not appid.endswith('.' + BUNDLE_ID):
            raise RuntimeError(f'profile App ID {appid} does not match {BUNDLE_ID}')
        team = appid.split('.', 1)[0]
    work = app.parent
    ent, base = work / 'wine.entitlements', work / 'wine-base.entitlements'
    entitlements(ent, team)
    entitlements(base, None)
    opts = ['-f', '-s', identity]
    if identity != '-':
        opts += ['--timestamp', '-o', 'runtime']
    contents = app / 'Contents'
    loader_app = contents / 'lib/wine/aarch64-unix/wine.app'
    for path in sorted(contents.rglob('*')):
        if not is_macho(path) or path == contents / 'MacOS/wine' or loader_app in path.parents:
            continue
        if apple_signed(path):
            continue
        kind = subprocess.check_output(['file', '-b', str(path)], text=True)
        extra = ['--entitlements', str(base)] if 'executable' in kind else []
        run('codesign', *opts, *extra, str(path), stderr=subprocess.DEVNULL)
    if before_seal:
        before_seal()
    for target in (loader_app, contents / 'MacOS/wine', app):
        run('codesign', *opts, '--entitlements', str(ent), str(target), stderr=subprocess.DEVNULL)
    run('codesign', '--verify', '--strict', '--deep', str(app))
    ent.unlink()
    base.unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stage', type=Path, default=ROOT / 'stage/metalsharp-wine-5.0-arm64')
    p.add_argument('--wine-source', type=Path, default=ROOT / 'src/wine')
    p.add_argument('--icon', type=Path,
                   default=Path('/Volumes/AverySSD/BedrockOnMacOS/sites/blockintosh/dist/assets/blockintosh-icon.png'))
    p.add_argument('--output', type=Path, default=ROOT / 'dist' / (NAME + '.app'))
    p.add_argument('--identity', default='Developer ID Application: AVERY ALEXANDER FELTS (TQK8H7V7RP)')
    p.add_argument('--profile', type=Path, default=FEX_ROOT / 'signing/MetalSharp_Wine.provisionprofile')
    p.add_argument('--version', default='1.0')
    p.add_argument('--blockintosh', type=Path, default=Path('/Volumes/AverySSD/BedrockOnMacOS'),
                   help="BedrockOnMacOS checkout whose sources.lock.json record this runtime's is based on")
    p.add_argument('--skip-removals', action='store_true', help='Keep every file (for bisecting)')
    p.add_argument('--skip-strip', action='store_true', help='Keep debug info (for bisecting)')
    p.add_argument('--keep', action='append', default=[], help='A REMOVE entry to keep (for bisecting)')
    p.add_argument('--skip-dylib-prune', action='store_true', help='Keep every lib/*.dylib (for bisecting)')
    p.add_argument('--keep-metalsharp-share', action='store_true', help='Keep all of share/metalsharp (for bisecting)')
    args = p.parse_args()
    app = args.output.resolve()
    if app.exists():
        shutil.rmtree(app)
    app.parent.mkdir(parents=True, exist_ok=True)
    original = size(args.stage)
    with tempfile.TemporaryDirectory(prefix='.blockintosh-wine-', dir=app.parent) as tmp:
        work = Path(tmp) / 'runtime'
        run('cp', '-cR', str(args.stage), str(work))
        for rel in ([] if args.skip_removals else [r for r in REMOVE if r not in args.keep]):
            target = work / rel
            if target.is_dir() and not target.is_symlink():
                shutil.rmtree(target)
            elif target.exists() or target.is_symlink():
                target.unlink()
        share = work / 'share/metalsharp'
        kept = share / KEEP_IN_METALSHARP_SHARE
        if not args.skip_removals and not args.keep_metalsharp_share:
            holding = Path(tmp) / 'etc'
            shutil.move(str(kept), str(holding))
            shutil.rmtree(share)
            kept.parent.mkdir(parents=True)
            shutil.move(str(holding), str(kept))
        for name in LANE_CONFIGS:
            shutil.copy2(LANE_CONFIG_SOURCE / name, kept / name)
        dxvk = work / 'lib/dxvk'
        for path in ([] if args.skip_removals else sorted(dxvk.rglob('*'), reverse=True)):
            rel = path.relative_to(dxvk).as_posix()
            if path.is_file() and rel not in DXVK_KEEP:
                path.unlink()
            elif path.is_dir() and not any(path.iterdir()):
                path.rmdir()
        for path in (work / 'bin').iterdir():
            if path.name not in BIN_KEEP:
                path.unlink()
        pruned = size(work)
        dylibs, keep = dylib_closure(work)
        dropped = [] if args.skip_removals or args.skip_dylib_prune else sorted(n for n in dylibs if n not in keep)
        for name in dropped:
            (work / 'lib' / name).unlink()
        stripped_pe = 0 if args.skip_strip else strip_pe(work / 'lib')
        stripped_macho = 0 if args.skip_strip else strip_macho(work)
        runtime = size(work)

        # App layout, as MetalSharp-Wine's scripts/sign-app.sh.
        contents = app / 'Contents'
        (contents / 'MacOS').mkdir(parents=True)
        for name in ('lib', 'share', 'libexec'):
            shutil.move(str(work / name), str(contents / name))
        shutil.move(str(work / 'bin/wine-launcher'), str(contents / 'MacOS/wine'))
        shutil.move(str(work / 'bin/wineserver'), str(contents / 'MacOS/wineserver'))
        (contents / 'bin').symlink_to('MacOS')
        unix = contents / 'lib/wine/aarch64-unix'
        loader_app = unix / 'wine.app'
        (loader_app / 'Contents/MacOS').mkdir(parents=True)
        shutil.move(str(unix / 'wine'), str(loader_app / 'Contents/MacOS/wine'))
        subprocess.run(['install_name_tool', '-add_rpath', '@executable_path/../../../../..',
                        str(loader_app / 'Contents/MacOS/wine')], stderr=subprocess.DEVNULL)
        (unix / 'wine').symlink_to('wine.app/Contents/MacOS/wine')
        template = (args.wine_source / 'loader/wine_info.plist.in').read_text()
        (loader_app / 'Contents/Info.plist').write_text(
            template.replace('org.winehq.wine', BUNDLE_ID).replace('@PACKAGE_VERSION@', '11.20')
            # The loader's name, which macOS shows for the running game (Activity Monitor, dialogs, crash reports)
            .replace('<string>MetalSharp Wine</string>', '<string>' + NAME + '</string>'))
        for resources in (contents / 'Resources', loader_app / 'Contents/Resources'):
            resources.mkdir(parents=True, exist_ok=True)
        make_icns(args.icon, contents / 'Resources')
        shutil.copy2(contents / 'Resources' / (ICON + '.icns'), loader_app / 'Contents/Resources')
        run('plutil', '-insert', 'CFBundleIconFile', '-string', ICON, str(loader_app / 'Contents/Info.plist'))
        info_plist(contents / 'Info.plist', 'wine', args.version)
        if args.profile and args.identity != '-':
            shutil.copy2(args.profile, contents / 'embedded.provisionprofile')
            shutil.copy2(args.profile, loader_app / 'Contents/embedded.provisionprofile')

    def write_records():
        # The record Blockintosh's launcher checks (sources.lock.json: metalsharp_blockintosh), for
        # this runtime: its core, driver and every graphics file, after stripping.
        contents = app / 'Contents'
        sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        graphics = {}
        for name in ('lib/mullion', 'lib/vkd3d-proton', 'lib/dxvk', 'lib/winemetalgl', 'share/licenses',
                     'share/metalsharp/' + KEEP_IN_METALSHARP_SHARE):
            for path in sorted((contents / name).rglob('*')):
                if path.is_file() and not path.is_symlink():
                    graphics[path.relative_to(contents).as_posix()] = sha(path)
        record = {'name': NAME, 'base': 'metalsharp-wine-5.0-arm64 + Blockintosh patches/metalsharp5',
                  'coreSHA256': sha(contents / 'lib/wine/aarch64-unix/ntdll.so'),
                  'driverSHA256': sha(contents / 'lib/wine/aarch64-unix/winemac.so'),
                  'removed': REMOVE + ['share/metalsharp (except ' + KEEP_IN_METALSHARP_SHARE + ')'],
                  'laneConfigs': {name: 'share/metalsharp/' + KEEP_IN_METALSHARP_SHARE + '/' + name
                                  for name in ['mullion.conf', 'winemac.conf'] + LANE_CONFIGS},
                  'dxvkKept': sorted(DXVK_KEEP), 'dylibsRemoved': dropped,
                  'graphicsSHA256': graphics}
        (contents / 'Resources/blockintosh-runtime.json').write_text(json.dumps(record, indent=2) + '\n')

        # Blockintosh's launcher (launcher_metalsharp.require_integration) checks .blockintosh-runtime.json at the
        # runtime root against sources.lock.json's metalsharp_blockintosh. Same record, with this runtime's
        # patched core and driver and its stripped graphics files; written before signing so the seal covers it.
        lock = json.loads((args.blockintosh / 'sources.lock.json').read_text())['metalsharp_blockintosh']
        blockintosh_graphics = {}
        for name in ('lib/mullion', 'lib/vkd3d-proton', 'lib/dxvk', 'share/licenses'):
            for path in sorted((contents / name).rglob('*')):
                if path.is_file() and not path.is_symlink():
                    blockintosh_graphics[path.relative_to(contents).as_posix()] = sha(path)
        for name in ('lib/libMoltenVK.dylib', 'lib/libvulkan.1.dylib', 'lib/libmetalirconverter.dylib',
                     'share/vulkan/icd.d/MoltenVK_icd.json', 'lib/wine/aarch64-unix/winemetal.so',
                     'lib/wine/aarch64-unix/win32u.so', 'lib/wine/aarch64-windows/winemetal.dll',
                     'lib/wine/aarch64-windows/nvapi64.dll', 'lib/wine/aarch64-windows/nvngx.dll',
                     'lib/wine/aarch64-windows/_nvngx.dll', 'lib/wine/aarch64-windows/libarm64ecfex.dll',
                     'lib/wine/aarch64-windows/libwow64fex.dll'):
            if (contents / name).is_file():
                blockintosh_graphics[name] = sha(contents / name)
        blockintosh_record = dict(lock, recipe='Blockintosh-Wine/scripts/build-blockintosh-wine.py',
                                  driverSHA256=record['driverSHA256'], coreSHA256=record['coreSHA256'],
                                  graphicsSHA256=blockintosh_graphics, blockintoshWine=args.version)
        # In Resources (codesign allows no loose files directly in Contents); a runtime folder for Blockintosh
        # links bin, lib, share and libexec here and .blockintosh-runtime.json to this file.
        (contents / 'Resources/.blockintosh-runtime.json').write_text(json.dumps(blockintosh_record, indent=2) + '\n')


    sign(app, args.identity, args.profile if args.identity != '-' else None, before_seal=write_records)
    print(f'release: {human(original)}  after removals: {human(pruned)}  after stripping: {human(runtime)}'
          f'  app: {human(size(app))}')
    print(f'stripped {stripped_pe} PE files and {stripped_macho} Mach-O files; removed {len(dropped)} unused dylibs:',
          ', '.join(dropped))
    print(app)


if __name__ == '__main__':
    main()
