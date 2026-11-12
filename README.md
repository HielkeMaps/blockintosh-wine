# Blockintosh Wine

The Wine runtimes for [Blockintosh](https://github.com/multision/BedrockOnMacOS): MetalSharp Wine 6.0 with
Blockintosh's window, input and game host patches, cut down to what Minecraft Bedrock needs. Two builds:

- **arm64 (FEX)**, `Blockintosh Wine.app`: Wine 11.20 for Apple silicon, running x86-64 Minecraft Bedrock through
  FEX, with
  - **DirectX 12 ray tracing** on VKD3D-Proton-MacOS 5.4 and MoltenVK (Minecraft's Ray Traced mode, RTX resource
    packs)
  - **DLSS** through MetalFX's temporal scaler, at the scale `METALSHARP_DLSS_SCALE` names (Performance, Balanced,
    Quality, ...), on VKD3D-Proton and Mullion
  - Mullion 5b9d0fd7 and WineMetalGL 3.9.0
- **x86_64 (Rosetta)**, `Blockintosh Wine x86_64.app`: MetalSharp Wine 6.0's x86_64 Wine 11.17, with
  - **D3DMetal**: Apple's Direct3D 12 and 11 from Game Porting Toolkit 3.0 and 4.0 beta 3, unmodified and
    Apple-signed, with Apple's `nvngx-on-metalfx` for DLSS
  - Mullion 5b9d0fd7 (Direct3D 12, 11, 10, with ray tracing and DLSS on MetalFX), the VKD3D / DXVK lane
    (VKD3D-Proton-MacOS 5.4, ray tracing, DLSS on MetalFX) and WineMetalGL

For **Intel Macs**, [`intel/`](intel/README.md) has a separate, experimental build: upstream Wine 11.20 with DXVK
patched for MoltenVK (Direct3D 11 only), tested on macOS 13.

## Releases

| Release | Base | Graphics | Blockintosh |
|---|---|---|---|
| [3.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v3.0) (latest) | MetalSharp Wine 6.0 | VKD3D-Proton-MacOS 5.4, Mullion 5b9d0fd7 | 0.6.7 build 79.5 and later bundle it |
| [2.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v2.0) | MetalSharp Wine 6.0 | VKD3D-Proton-MacOS 5.3, Mullion f5dad40e | |
| [1.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v1.0) | MetalSharp Wine 5.0 | VKD3D-Proton-MacOS 5.0, with Blockintosh's patches | 0.6.6 build 72 and 73 |

Each release's patches and build scripts are on its `release/<version>` branch; `main` follows the latest.

## 3.0

The [v3.0 release](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v3.0):

| | |
|---|---|
| `Blockintosh-Wine-3.0-arm64.zip` | `Blockintosh Wine.app`, signed with a Developer ID and the provisioning profile that grants FEX's cross-architecture entitlement, and `MinecraftFEXGameHost.app` / `MinecraftPreviewFEXGameHost.app`, Blockintosh's arm64 game hosts for it, signed the same way (the runtime's loader starts a host with 4K pages, which macOS allows only for an entitled binary) |
| `Blockintosh-Wine-3.0-x86_64.zip` | `Blockintosh Wine x86_64.app`, signed with a Developer ID, and `MinecraftGameHost.app` / `MinecraftPreviewGameHost.app`, Blockintosh's x86_64 game hosts for it |
| `SHA256SUMS` | checksums of both |

Both need macOS 15 or later on Apple silicon. The arm64 build needs macOS 26.4 or later for 32-bit x86 programs;
the x86_64 build needs Rosetta 2.

### Install into Blockintosh

Blockintosh's release app bundles both builds, so players don't install this separately. In a BedrockOnMacOS
development checkout whose `sources.lock.json` pins this release (`blockintosh_wine_release`):

```bash
python3 scripts/install-metalsharp.py
```

downloads the arm64 release with the GitHub CLI (`gh`, signed in with access to this repository), or

```bash
python3 scripts/install-metalsharp.py --archive ~/Downloads/Blockintosh-Wine-3.0-arm64.zip
```

installs a downloaded zip. It checks the zip's SHA-256, puts the runtime in
`artifacts/runtime/engines/blockintosh-wine-3.0-arm64` (the app, with `bin`, `lib`, `share`, `libexec` and its
record linked relative to it) and the hosts in `artifacts/`, where they find the runtime by a relative path and
check its `ntdll.so`. The x86_64 build goes in `artifacts/runtime/engines/blockintosh-wine-3.0-x86_64` the same
way (`build_runtime.install_runtime_app`), its hosts in `artifacts/`.

Blockintosh's Rosetta lanes select the x86_64 build's renderers as they select mcSoda's:
`CX_ACTIVE_GRAPHICS_BACKEND=d3dmetal` (with `WINE_GPTK_LIBD3DSHARED_PATH` naming a D3DMetal's
`external/libd3dshared.dylib`, here one of `share/metalsharp/runtime/d3dmetal-gptk3` and
`d3dmetal-gptk4-beta3`) or `dxmt` (Mullion). `GRAPHICS_BACKEND=vkd3d` selects the VKD3D / DXVK lane.

## Changes

### 3.0, from 2.0

- **Mullion 5b9d0fd7** (from f5dad40e) on both builds:
  - DXGI reports a Windows driver version (32.0.65535.65535). All ones read as driver 65535.65535.65535.65535,
    which Minecraft's ray tracing check turned down: RTX was greyed out on Mullion.
  - Its NGX core reads `METALSHARP_DLSS_SCALE`, so DLSS renders at the scale Blockintosh's DLSS quality setting
    picks, as VKD3D-Proton's NGX core does.
  - Plus Mullion's present pacing, pipeline archive and capture fixes since f5dad40e.
- **VKD3D-Proton-MacOS 5.4** (from 5.3) and its MoltenVK, on both builds: ExecuteIndirect root CBVs through
  MoltenVK's device-generated commands, sparse BC textures (CONTROL), ray tracing shader tables with a stride of 0.
- **x86_64 Wine** (`patches/wine-x86_64.patch`): D3DMetal takes a MetalFX factor from `D3DMETAL_METALFX_CONFIG`
  (written as `mullion.conf`'s lines), so a GPTK game is shown the display divided by it and renders smaller, for
  Blockintosh's MetalFX spatial upscaling of D3DMetal.
- **Build**: the build string is `wine-... (Blockintosh Wine 3.0)`; `scripts/update-graphics.py --app` puts the
  graphics above into a built app (Mullion, VKD3D-Proton, MoltenVK), updates its record and signs it.

### 2.0, from 1.0

- **Base**: MetalSharp Wine 6.0 (5.0 before). On the arm64 build that brings FEX's x86 accuracy work
  (undefined flags as Intel leaves them, x87 state across exceptions, debug-register breakpoints, execute faults
  at the first unfetchable byte, re-translation of code rewritten through another view, a suspend that reaches
  threads spinning in conditional loops), faster x86 callbacks through FEX's call-ret stack and faster cold
  starts. See the [MetalSharp Wine 6.0 notes](https://github.com/metalsharp/MetalSharp-Wine/releases/tag/v6.0).
- **Graphics**: VKD3D-Proton-MacOS 5.3 (from 5.0) with the Metal Shader Converter bridge, Mullion f5dad40e and
  WineMetalGL 3.9.0, as MetalSharp Wine 6.0 ships them. Blockintosh 1.0's MoltenVK, VKD3D-Proton, NGX core and
  WineMetalGL patches are part of those releases now (VKD3D-Proton-MacOS 157453a, WineMetalGL #87), so this
  repository no longer carries them.
- **The x86_64 build** is new.
- **Wine** (`patches/wine.patch`, arm64; `patches/wine-x86_64.patch`, x86_64): Blockintosh's window/input parity
  and host/MetalFX loader patches (BedrockOnMacOS `patches/metalsharp5`), VKD3D-Proton at feature level 12_2 by
  default (`patches/0001-default-vkd3d-feature-level-12_2.patch`) and the build string
  `wine-… (Blockintosh Wine 2.0)`. Ported to the x86_64 Wine:
  - its D3DMetal code already defines `WineMetalLayer`, so the patch uses that one
  - the host chain through `start.exe` is arm64's; under Rosetta Blockintosh runs its host directly, so a process
    with `BOM_GAME_HOST_EXEC` is the launched game (its GPU, DLSS and saved resolution)
  - `CX_ACTIVE_GRAPHICS_BACKEND` and `WINE_GPTK_LIBD3DSHARED_PATH` stand in for `GRAPHICS_BACKEND` and
    `D3DMETAL_RUNTIME_DIR`

`patches/BASES.txt` lists the commit each patch applies to.

## Building

`scripts/build-blockintosh-wine.py --arch arm64|x86_64` builds the app from the MetalSharp Wine 6.0 release
(the `metalsharp-wine-6.0-arm64.tar.xz` folder, or `MetalSharp-Wine-x86_64.app` from
`MetalSharp-Wine-6.0-x86_64.zip`) with `ntdll.so` and `winemac.so` built from the patched source swapped in: it
removes what Minecraft doesn't use (.NET, web pages, Steam, Unity/FNA/XNA, launcher shims, MetalSharp's tools,
the compilers), strips debug info (D3DMetal and the signed NGX cores are left as they are), adds the icon and signs
it. Signing the arm64 app needs a Developer ID and a provisioning profile with the cross-architecture entitlement
for the bundle ID `com.metalsharp.wine`; the x86_64 app needs only the Developer ID.

Then `scripts/update-graphics.py --app <app> --arch arm64|x86_64` (with `BOM_MULLION` and `BOM_SIGN_IDENTITY`
set) adds the newer graphics: `--vkd3d-arm64`, `--vkd3d-x86_64` and `--moltenvk` name the VKD3D-Proton-MacOS
release packages, Mullion comes from its build trees, and `--mullion-commit` names its commit.
`BedrockOnMacOS/scripts/build-game-host.py` builds the hosts against the runtime installed at its final path.

`scripts/test-wineboot.sh` creates a fresh prefix with a time limit; `scripts/run-probe.sh` runs a probe in one.

## Licenses

Wine and VKD3D-Proton are LGPL 2.1; MoltenVK is Apache 2.0; FEX is MIT; D3DMetal is under Apple's license. Each
component's license is in the app's `Contents/share/licenses`.
