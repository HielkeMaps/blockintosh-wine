# Contributing to Blockintosh Wine

Thanks for helping. Blockintosh Wine is the Wine runtime [Blockintosh](https://github.com/multision/BedrockOnMacOS)
runs Minecraft Bedrock with: MetalSharp Wine with a few Blockintosh patches, cut down to what the game needs.

## Reports

Open an issue with:
- the Blockintosh version, and which build it runs (arm64 / FEX, or x86_64 / Rosetta);
- the renderer (Mullion, VKD3D, D3DMetal) and whether ray tracing or DLSS is on;
- the macOS version and Mac model;
- what happened, and a log of the run if you have one. `WINEDEBUG=+loaddll,+seh,err` is a good start.

Problems with Blockintosh's app, launcher or game hosts belong in
[BedrockOnMacOS](https://github.com/multision/BedrockOnMacOS). Security issues never go in a public issue: see
[SECURITY.md](SECURITY.md).

## Where changes go

| Change | Where |
|---|---|
| Blockintosh's Wine changes | `patches/wine.patch` (arm64) and `patches/wine-x86_64.patch` (x86_64). A change to one usually belongs in both |
| What the app keeps, removes or signs | `scripts/build-blockintosh-wine.py` |
| Wine, FEX or anything not specific to Minecraft | [MetalSharp Wine](https://github.com/metalsharp/MetalSharp-Wine), which Blockintosh Wine is built on |
| Mullion | [dttdrv/mullion](https://github.com/dttdrv/mullion) |
| VKD3D-Proton, DXVK, MoltenVK | [MetalVulkan](https://github.com/metalsharp/MetalVulkan) |

## Making a patch change

1. Check out MetalSharp Wine's source at the commit `patches/BASES.txt` names (`source/wine` for arm64,
   `source/wine-x86_64` for x86_64), and apply the current patch.
2. Make the change, then build and test it: [docs/BUILDING.md](docs/BUILDING.md).
3. Regenerate the patch from that tree (`git diff <base> > patches/wine.patch`), so it still applies to the base
   without fuzz.
4. Open a pull request against `main`. Say what Minecraft does without the change, and how you tested it.

## Style

- One change per pull request, with a commit message that says what changed and why.
- Keep the docs current: README.md, docs/BUILDING.md, and docs/CHANGES.md for a change that ships in a release.
