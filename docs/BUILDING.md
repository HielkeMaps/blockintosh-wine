# Building Blockintosh Wine

A Blockintosh Wine app is a MetalSharp Wine release with Blockintosh's Wine patches built in, cut down to what
Minecraft Bedrock needs and signed. Nothing here builds Wine from scratch. You build three modules from the patched
source, and `scripts/build-blockintosh-wine.py` assembles the app around them.

## What you need

- macOS 15 or later on Apple silicon, with the Xcode command line tools.
- The MetalSharp Wine release this branch is based on (9.0 on `main`; `patches/BASES.txt` names it):
  - arm64: the relocatable folder from `metalsharp-wine-9.0-arm64.tar.xz`;
  - x86_64: `MetalSharp-Wine-x86_64.app` from `MetalSharp-Wine-9.0-x86_64.zip`.
- A Wine build tree of the matching source, with the patch applied:
  - arm64: [MetalSharp Wine](https://github.com/metalsharp/MetalSharp-Wine)'s `source/wine` at the commit
    `patches/BASES.txt` names, with `patches/wine.patch`;
  - x86_64: its `source/wine-x86_64` at the commit named there, with `patches/wine-x86_64.patch`.

  Build `dlls/ntdll/ntdll.so`, `dlls/winemac.drv/winemac.so` and `dlls/imm32`, including imm32's Windows side
  (`aarch64-windows` on arm64, `x86_64-windows` on x86_64). MetalSharp Wine's `docs/BUILDING.md` and
  `docs/X86_64.md` describe configuring those trees.
- A MetalSharp Wine checkout, for its llvm-mingw toolchain (`llvm-strip`) and, to sign the arm64 app with a
  Developer ID, its provisioning profile. On x86_64, MinGW's `x86_64-w64-mingw32-strip` (Homebrew `mingw-w64`).
- arm64: the VKD3D lane's signed NGX core and NVAPI from MetalVulkan 7.0's `vkd3d-proton-v7.0-arm64` release, in
  `downloads/metalvulkan-ngx-v7.0` next to this repository. `osslsigncode` checks the core's signature.

## Settings

The script finds those inputs next to this repository by default. The environment can name them elsewhere:

| Variable | What | Default |
|---|---|---|
| `BOM_METALSHARP_WINE` | the MetalSharp Wine checkout | `../MetalSharp-Wine` |
| `BOM_BEDROCK` | a [BedrockOnMacOS](https://github.com/multision/BedrockOnMacOS) checkout, for the app icon (`--icon` names another) | `../BedrockOnMacOS` |
| `BOM_LANE_CONFIGS` | MetalVulkan's install folder, with `vkd3d.conf` and `dxvk.conf` | `../metalvulkan/install` |
| `BOM_SIGN_IDENTITY` | the Developer ID Application identity (`--identity`) | none: required |

`--stage` names the unpacked release, `--build` the Wine build tree, and `--output` the app to write (default
`../dist/<name>.app`).

## Build

```bash
python3 scripts/build-blockintosh-wine.py --arch arm64 --stage <release folder> --build <wine build tree>
python3 scripts/build-blockintosh-wine.py --arch x86_64 --stage <MetalSharp-Wine-x86_64.app> --build <wine build tree>
```

The script:
- copies the release and swaps in the patched `ntdll.so`, `winemac.so` and `imm32.dll`;
- removes what Minecraft doesn't use: .NET, web pages, Steam, Unity/FNA/XNA, launcher shims, MetalSharp's tools,
  the compilers, Zink, KosmicKrisp and MetalVR;
- strips debug info, leaving D3DMetal and the signed NGX cores as they are;
- on arm64, adds the VKD3D lane's NGX core and NVAPI;
- adds the icon, writes the app's record of what it was built from, and signs it.

`--help` lists the options for bisecting a problem build, such as keeping the files the script would remove.

## Signing

Both apps are signed with a Developer ID, hardened runtime and secure timestamps. The script stops before building
without one: Blockintosh runs only Developer ID signed runtimes.

- **arm64** also needs a provisioning profile that grants FEX's cross-architecture entitlement for the bundle ID
  `com.metalsharp.wine` (`--profile`; default `signing/MetalSharp_Wine.provisionprofile` in the MetalSharp Wine
  checkout). The app keeps MetalSharp Wine's bundle ID because the entitlement is granted only to it. Without the
  entitlement FEX can't run x86 programs.
- **x86_64** needs no profile.

## Newer graphics

`scripts/update-graphics.py --app <app> --arch arm64|x86_64` puts newer graphics than the base's into a built
app. `BOM_MULLION` names a Mullion checkout with `build-arm64ec` and `build-x86mac-win64` built, and
`BOM_SIGN_IDENTITY` the identity. `--vkd3d-arm64`, `--vkd3d-x86_64` and `--moltenvk` name the release packages,
and `--mullion-commit` names Mullion's commit. Only 3.0 needed it; later releases ship their base's graphics.

## Game hosts

Blockintosh's game hosts (`MinecraftFEXGameHost.app` and the others) are built by BedrockOnMacOS's
`scripts/build-game-host.py`, against the runtime installed at its final path.

## Testing

- `scripts/test-wineboot.sh "<app>.app" <prefix> [seconds]` creates a fresh prefix with a time limit, then stops
  everything still using it.
- `scripts/run-probe.sh "<app>.app" <prefix> <seconds> <program.exe> [args...]` runs one program in a prefix the
  same way.
