# Changelog

## 0.4.0

- Moved compatible Manim fades and transforms into vertex shaders, reused GPU buffers and overlapped frame conversion with readback.
- Added `--fast` for continuous MP4 encoding with NVENC, Intel Quick Sync or CPU x264, plus `--encoder` to select a codec.
- Added `python -m chempal render` with automatic OpenGL selection, a bond drawing check, optional GPU frame conversion, and Cairo fallback.
- Batched OpenGL orbital faces and cached stationary layers. Added `python -m chempal --gpu-info` to check the active device.

## 0.3.1

- Packaged the updated README with GitHub links that work from PyPI.
- Added GitHub links for the repository, documentation, issues, and changelog to the distribution metadata.
- Added three looping previews, a standalone quickstart scene, and launch keywords.
- Documented the SN2 scene and added runnable E2, Cannizzaro, and aldol addition scenes.

## 0.3.0

- Added sequential electron flow previews and per-arrow captions inside a single reaction step.
- Added `aim_at` and `label` to `Step.arrow()`.
- Added polar atom placement, bond-based ring fusion, and connected-fragment movement.
- Added automatic lone-pair and formal-charge placement for 2D diagrams.
- Added runnable arrow-by-arrow and fused-ring examples and expanded the mechanism API reference.

## 0.2.0

- Added electronic effects, resonance contributors and hybrids, and noncovalent contact overlays.
- Added independently movable molecular fragments, hydration and micelle scenes, and induced dipoles.
- Added phase-colored atomic orbitals, overlap diagrams, and electron configuration animations.
- Kept ChemPal objects grouped during native Manim animations and preserved diagram placement between reaction steps.
- Added the MIT license.

## 0.1.0

- Added Lewis structures, reaction steps, electron-flow arrows, and mechanism presets.
- Added stereochemistry, geometry, hybridization, coordination compounds, and reaction energy profiles.
- Added crystal-field and electronic absorption visualizations.

The version tags were reconstructed from the source distribution archives during the GitHub import. Their commits record the import order.
