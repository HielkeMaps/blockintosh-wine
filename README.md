# Blockintosh Wine

The Wine runtime for [Blockintosh](https://github.com/multision/BedrockOnMacOS) on Apple silicon: Wine 11.20
(fd0fa901) from MetalSharp Wine 5.0, with Blockintosh's window and input patches, running x86-64 Minecraft
Bedrock through FEX, with:

- **DirectX 12 ray tracing** on VKD3D-Proton and MoltenVK (Minecraft's Ray Traced mode, RTX resource packs)
- **DLSS** through MetalFX's temporal scaler, rendering at Performance scale by default
  (`METALSHARP_DLSS_SCALE`)
- Mullion (DXMT) and WineMetalGL as in MetalSharp Wine

## 1.0

The [v1.0 release](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v1.0) is
`Blockintosh-Wine-1.0-arm64.zip`:

| | |
|---|---|
| `Blockintosh Wine.app` | the runtime, signed with a Developer ID and the provisioning profile that grants FEX's cross-architecture entitlement |
| `MinecraftFEXGameHost.app`, `MinecraftPreviewFEXGameHost.app` | Blockintosh's arm64 game hosts for this runtime, signed the same way: the runtime's loader starts a host with 4K pages, which macOS allows only for an entitled binary |

Requires macOS 15 or later on Apple silicon.

### Install into Blockintosh

In a BedrockOnMacOS checkout whose `sources.lock.json` pins this release (`blockintosh_wine_release`):

```bash
python3 scripts/install-metalsharp.py
```

downloads the release with the GitHub CLI (`gh`, signed in with access to this repository), or

```bash
python3 scripts/install-metalsharp.py --archive ~/Downloads/Blockintosh-Wine-1.0-arm64.zip
```

installs a downloaded zip. It checks the zip's SHA-256, puts the runtime in
`artifacts/runtime/engines/blockintosh-wine-1.0-arm64` (the app, with `bin`, `lib`, `share`, `libexec` and its
record linked relative to it) and the hosts in `artifacts/`, where they find the runtime by a relative path and
check its `ntdll.so`.

A new Wine prefix needs nothing else: Wine's first boot puts the signed NGX core in `system32`, and the first
DirectX call on the VKD3D lane with DLSS or RTX on registers it (NVIDIA's NGXCore registry values) and trusts its
certificate.

## What changed from MetalSharp Wine 5.0

- **Wine** (`patches/wine.patch`): Blockintosh's window/input parity and host/MetalFX loader patches
  (from BedrockOnMacOS `patches/metalsharp5`), VKD3D-Proton at feature level 12_2 by default
  (`patches/0001-default-vkd3d-feature-level-12_2.patch`), and the build string
  `wine-11.20-… (Blockintosh Wine 1.0)` (`BLOCKINTOSH_VERSION`).
- **MoltenVK** (`patches/moltenvk.patch`):
  - acceleration-structure copies (compaction, clones) get Metal memory of their own: placed in the app's,
    a compacted BLAS ran past the size the app was told into the next one, breaking chunks (missing or wrong
    geometry, mirror-like materials) and hanging traversal
  - null and unknown BLAS addresses in TLAS instances and ray queries find an empty structure instead of
    faulting the GPU
  - BLAS vertices Metal can't read in place (offsets or strides that aren't multiples of 4, stride 0) are
    repacked
  - trace categories `rt` and `resource` (off unless `METALSHARP_TRACE` names them)
- **VKD3D-Proton** (`patches/vkd3d-proton.patch`): a null RTAS descriptor stores its address, not the
  descriptor's location; ray-query SPIR-V falls back to SPIRV-Cross; resource and descriptor tracing.
- **NGX core** (`patches/vkd3d-proton-macos-ngx.patch`): `METALSHARP_DLSS_SCALE` sets the render scale for every
  DLSS mode (a mode name or 0.25–1).
- **WineMetalGL** (`patches/winemetalgl.patch`): pixel formats report 32 colour bits, so Minecraft's OpenGL probe
  finds one instead of retrying forever.

`patches/BASES.txt` lists the commit each patch applies to.

## Building

`scripts/build-blockintosh-wine.py` builds `Blockintosh Wine.app` from an integrated stage (the
metalsharp-wine-5.0-arm64 release with the patched `ntdll.so`, `winemac.so` and graphics libraries swapped in):
it removes what Minecraft doesn't use, strips debug info, adds the icon and signs it. Signing needs a Developer
ID and a provisioning profile with the cross-architecture entitlement for the bundle ID `com.metalsharp.wine`.
`scripts/test-wineboot.sh` creates a fresh prefix with a time limit; `scripts/run-probe.sh` runs a probe in one.

## Licenses

Wine and VKD3D-Proton are LGPL 2.1; MoltenVK is Apache 2.0; FEX is MIT. Each component's license is in
`Blockintosh Wine.app/Contents/share/licenses`.
