# Blockintosh Wine

The Wine runtimes for [Blockintosh](https://github.com/multision/BedrockOnMacOS): MetalSharp Wine 9.0 with
Blockintosh's window, input and game host patches, cut down to what Minecraft Bedrock needs. Two builds:

- **arm64 (FEX)**, `Blockintosh Wine.app`: Wine 11.20 for Apple silicon, running x86-64 Minecraft Bedrock through
  FEX, with
  - **DirectX 12 ray tracing** on [MetalVulkan](https://github.com/metalsharp/MetalVulkan) 7.0's VKD3D / DXVK
    lane (VKD3D-Proton for Direct3D 12, DXVK for 11 down to 3) and MoltenVK (Minecraft's Ray Traced mode, RTX
    resource packs)
  - **DLSS** through MetalFX's temporal scaler, at the scale `METALSHARP_DLSS_SCALE` names (Performance, Balanced,
    Quality, ...), on the VKD3D lane and Mullion
  - Mullion 2a311095 and WineMetalGL 4.1.0
- **x86_64 (Rosetta)**, `Blockintosh Wine x86_64.app`: MetalSharp Wine 9.0's x86_64 Wine 11.17, with
  - **D3DMetal**: Apple's Direct3D 12 and 11 from Game Porting Toolkit 3.0 and 4.0 beta 3, unmodified and
    Apple-signed, with Apple's `nvngx-on-metalfx` for DLSS
  - Mullion 2a311095 (Direct3D 12, 11, 10, with ray tracing and DLSS on MetalFX), the VKD3D / DXVK lane
    (MetalVulkan 7.0, Direct3D 12 down to 3, ray tracing, DLSS on MetalFX) and WineMetalGL 4.1.0

## Releases

| Release | Base | Graphics | Blockintosh |
|---|---|---|---|
| [5.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v5.0) (latest) | MetalSharp Wine 9.0 | MetalVulkan 7.0, Mullion 2a311095, WineMetalGL 4.1.0 | |
| [4.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v4.0) | MetalSharp Wine 8.0 | VKD3D-Proton-MacOS 6.0, Mullion alpha 4 (f62d816a), WineMetalGL 4.0.0 | |
| [3.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v3.0) | MetalSharp Wine 6.0 | VKD3D-Proton-MacOS 5.4, Mullion 5b9d0fd7 | 0.6.7 build 79.5 and later bundle it |
| [2.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v2.0) | MetalSharp Wine 6.0 | VKD3D-Proton-MacOS 5.3, Mullion f5dad40e | |
| [1.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v1.0) | MetalSharp Wine 5.0 | VKD3D-Proton-MacOS 5.0, with Blockintosh's patches | 0.6.6 build 72 and 73 |

Each release's patches and build scripts are on its `release/<version>` branch; `main` follows the latest.

## 5.0

The [v5.0 release](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v5.0):

| | |
|---|---|
| `Blockintosh-Wine-5.0-arm64.zip` | `Blockintosh Wine.app`, signed with a Developer ID and the provisioning profile that grants FEX's cross-architecture entitlement, and `MinecraftFEXGameHost.app` / `MinecraftPreviewFEXGameHost.app`, Blockintosh's arm64 game hosts for it, signed the same way (the runtime's loader starts a host with 4K pages, which macOS allows only for an entitled binary) |
| `Blockintosh-Wine-5.0-x86_64.zip` | `Blockintosh Wine x86_64.app`, signed with a Developer ID, and `MinecraftGameHost.app` / `MinecraftPreviewGameHost.app`, Blockintosh's x86_64 game hosts for it |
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
python3 scripts/install-metalsharp.py --archive ~/Downloads/Blockintosh-Wine-5.0-arm64.zip
```

installs a downloaded zip. It checks the zip's SHA-256, puts the runtime in
`artifacts/runtime/engines/blockintosh-wine-5.0-arm64` (the app, with `bin`, `lib`, `share`, `libexec` and its
record linked relative to it) and the hosts in `artifacts/`, where they find the runtime by a relative path and
check its `ntdll.so`. The x86_64 build goes in `artifacts/runtime/engines/blockintosh-wine-5.0-x86_64` the same
way (`build_runtime.install_runtime_app`), its hosts in `artifacts/`.

Blockintosh's Rosetta lanes select the x86_64 build's renderers as they select mcSoda's:
`CX_ACTIVE_GRAPHICS_BACKEND=d3dmetal` (with `WINE_GPTK_LIBD3DSHARED_PATH` naming a D3DMetal's
`external/libd3dshared.dylib`, here one of `share/metalsharp/runtime/d3dmetal-gptk3` and
`d3dmetal-gptk4-beta3`) or `dxmt` (Mullion). `GRAPHICS_BACKEND=vkd3d` selects the VKD3D / DXVK lane.

## Changes

### 5.0, from 4.0

- **Base**: MetalSharp Wine 9.0 (8.0 before). See the
  [MetalSharp Wine 9.0 notes](https://github.com/metalsharp/MetalSharp-Wine/releases/tag/v9.0). For Minecraft:
  - **MetalVulkan 7.0**: VKD3D-Proton-MacOS renamed, with DXVK in it. On arm64 it is one lane from Direct3D 12
    down to 3 (VKD3D-Proton for D3D12; DXVK, ARM64X and i386, for DXGI and D3D11 down to D3D3), as on x86_64. Its
    hot CPU paths run on NEON on arm64 (CopyDescriptors up to 4.6x faster).
  - **Mullion 2a311095** (from f62d816a): Shader Model 6.8, Direct3D 11 tessellation on Metal's tessellator,
    DLSS hands MetalFX the reactive mask and jittered and display-resolution motion vectors, and MetalFX
    upscaling no longer holds a 144 Hz display to 48 fps.
  - **WineMetalGL 4.1.0** (from 4.0.0), the builtin `opengl32` on arm64 (`lib/wine-opengl`).
  - **FEX** (arm64): a 1 GiB JIT code buffer (`FEX_MAXCODEBUFFERSIZE`), TSO emulation off by default
    (`FEX_TSOENABLED=1` turns it on), MAP_JIT code buffers, and RDTSCP / RDPID.
  - **NEON in Wine** (arm64): `memcpy`, string, UTF-8 and GDI paths that ARM64EC ran without SIMD.
- **DLSS on the arm64 VKD3D lane**: MetalSharp Wine 9.0's arm64 release left the lane's NGX core and NVAPI
  (`lib/vkd3d-proton/x86_64-windows/nvngx.dll`, `nvapi64.dll`) out, so DLSS on that lane had no core. This build
  adds them from MetalVulkan 7.0's `vkd3d-proton-v7.0-arm64` release, with `nvngx.dll` signed with the Mullion NGX
  key (checked when building). MetalSharp-Wine #104 fixes the staging for its next release.
- **`lib/dxvk` stays whole** on arm64: it is the lane's DXGI and Direct3D 11 to 3 now (4.0 kept DXGI and D3D11).
- **Wine** (`patches/wine.patch`, `patches/wine-x86_64.patch`): the same Blockintosh changes on 9.0's sources;
  both applied without changes.
- **Build**: the build string is `wine-... (Blockintosh Wine 5.0)`.

### 4.0, from 3.0

- **Base**: MetalSharp Wine 8.0 (6.0 before), which takes in 7.0 as well. See the
  [MetalSharp Wine 8.0 notes](https://github.com/metalsharp/MetalSharp-Wine/releases/tag/v8.0). For Minecraft that
  is mostly graphics:
  - **Mullion alpha 4** (f62d816a, from 5b9d0fd7): faster loading (stored shaders made without parsing, a shader
    cache that doesn't wait on itself), ray tracing shaders converted once and kept, pipelines compiled off the
    draw path, and Direct3D-exact DXIL results.
  - **VKD3D-Proton-MacOS 6.0** (from 5.4): pipelines compile without blocking, converted shaders are kept on disk,
    ExecuteIndirect no longer ends a render pass, and DLSS passes its bias mask and jittered motion vectors to
    MetalFX. **DXVK-MacOS 3.1.1-macos.4** shares its MoltenVK.
  - **WineMetalGL 4.0.0** (from 3.9.0).
  - Mullion's NGX cores are signed by the fork's CI.
- **Graphics come with the base**: 3.0 added newer graphics to MetalSharp Wine 6.0 with
  `scripts/update-graphics.py`; 4.0 ships MetalSharp Wine 8.0's as they are.
- **Left out**, new in MetalSharp Wine 8.0 and for other programs: Zink and KosmicKrisp (`SharpGL_Switch`,
  `SharpVK_Switch`), MetalVR, the WebView2 installer, the Linux game host, and Steam's per-game rules.
- **Wine** (`patches/wine.patch`, `patches/wine-x86_64.patch`): the same Blockintosh changes on 8.0's sources.
  MetalSharp Wine 8.0 decides once, at start, whether a process is a launched game (a launcher's games are set
  up as the game is); Blockintosh's host check is part of that decision now, so a host's game gets the display,
  GPU and DLSS setup without launch files in the game's folder, as before.
- **Input methods**: `imm32.dll` honors `ImmDisableLegacyIME` (in `main` since 3.0, first released here). With
  a macOS input method selected (Japanese, Chinese, Korean), Minecraft's keys arrived as `VK_PROCESSKEY`: key
  bindings showed "Button 229" and movement keys did nothing.
- **Wine Mono** (x86_64): MetalSharp Wine 8.0 installs its bundled Mono 11.3.99 into a new prefix; this build
  leaves Mono out, so create prefixes with `mscoree` disabled (`WINEDLLOVERRIDES=mscoree,mshtml=d`), as
  Blockintosh does. Without it prefix setup waits on Wine's offer to download Mono.
- **Build**: the build string is `wine-... (Blockintosh Wine 4.0)`.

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

`scripts/build-blockintosh-wine.py --arch arm64|x86_64` builds the app from the MetalSharp Wine 9.0 release
(the `metalsharp-wine-9.0-arm64.tar.xz` folder, or `MetalSharp-Wine-x86_64.app` from
`MetalSharp-Wine-9.0-x86_64.zip`) with `ntdll.so`, `winemac.so` and `imm32.dll` built from the patched source
swapped in (the build tree needs the Windows side of `dlls/imm32` too: `aarch64-windows` on arm64, `x86_64-windows` on
x86_64). It
removes what Minecraft doesn't use (.NET, web pages, Steam, Unity/FNA/XNA, launcher shims, MetalSharp's tools,
the compilers, Zink, KosmicKrisp, MetalVR), strips debug info (D3DMetal and the signed NGX cores are left as they are), adds the icon and signs
it. On arm64 it adds the VKD3D lane's signed NGX core and NVAPI from MetalVulkan 7.0's `vkd3d-proton-v7.0-arm64`
release (`LANE_NGX`; `osslsigncode` checks the signature). Signing the arm64 app needs a Developer ID and a provisioning profile with the cross-architecture entitlement
for the bundle ID `com.metalsharp.wine`; the x86_64 app needs only the Developer ID.

`scripts/update-graphics.py --app <app> --arch arm64|x86_64` (with `BOM_MULLION` and `BOM_SIGN_IDENTITY`
set) puts newer graphics than the base's into a built app (3.0 used it; 4.0 and 5.0 don't need it): `--vkd3d-arm64`, `--vkd3d-x86_64` and `--moltenvk` name the VKD3D-Proton-MacOS
release packages, Mullion comes from its build trees, and `--mullion-commit` names its commit.
`BedrockOnMacOS/scripts/build-game-host.py` builds the hosts against the runtime installed at its final path.

`scripts/test-wineboot.sh` creates a fresh prefix with a time limit; `scripts/run-probe.sh` runs a probe in one.

## Licenses

Wine and VKD3D-Proton are LGPL 2.1; MoltenVK is Apache 2.0; FEX is MIT; D3DMetal is under Apple's license. Each
component's license is in the app's `Contents/share/licenses`.
