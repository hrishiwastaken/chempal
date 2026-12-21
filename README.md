# ChemPal

ChemPal is a [Manim Community](https://www.manim.community/) toolkit for animating chemistry. Give atoms stable IDs, draw the starting structure, then animate electron flow, bond changes, and movement in the same Manim scene. Build a mechanism one arrow at a time or show concerted arrows together.

[PyPI](https://pypi.org/project/chempal/) · [Releases and demo videos](https://github.com/hrishiwastaken/chempal/releases) · [Changelog](https://github.com/hrishiwastaken/chempal/blob/main/CHANGELOG.md) · [MIT License](https://github.com/hrishiwastaken/chempal/blob/main/LICENSE)

| SN2 substitution | Arrow-by-arrow playback | Fused ring layout |
| :---: | :---: | :---: |
| ![Hydroxide attacks methyl bromide as bromide leaves](https://raw.githubusercontent.com/hrishiwastaken/chempal/main/docs/previews/sn2.gif) | ![Two electron-flow arrows play in order before the structure changes](https://raw.githubusercontent.com/hrishiwastaken/chempal/main/docs/previews/sequential-arrows.gif) | ![A five-membered ring is drawn along an existing shared bond](https://raw.githubusercontent.com/hrishiwastaken/chempal/main/docs/previews/fused-rings.gif) |

## Quick start

Use Python 3.11 or newer. The examples were tested on Python 3.12 with Manim Community 0.20.1 and the Cairo renderer. ChemPal installs a compatible Manim version, and the included scenes use Pango text and Unicode labels.

```sh
python -m pip install chempal
```

Save this self-contained scene as `quickstart.py`.

```python
from manim import Scene

from chempal import Molecule, ReactionPlayer, presets


class ChlorineHomolysis(Scene):
    def construct(self):
        chlorine = (
            Molecule()
            .atom("left", "Cl", (-1.4, 0), pairs=("U", "L", "D"))
            .atom("right", "Cl", (1.4, 0), pairs=("U", "R", "D"))
            .bond("left", "right")
        )
        split = (
            presets.homolysis("left", "right", label="Light splits the Cl–Cl bond")
            .move("left", (-2.4, 0))
            .move("right", (2.4, 0))
        )
        ReactionPlayer(self, chlorine).draw().step(split, hold=1.5)
```

From the folder containing `quickstart.py`, render the scene with the same Python you used to install ChemPal.

```sh
python -m manim -ql quickstart.py ChlorineHomolysis
```

With the default Manim settings, find the video at `media/videos/quickstart/480p15/ChlorineHomolysis.mp4`. You can also [view the quickstart file](https://github.com/hrishiwastaken/chempal/blob/main/examples/quickstart.py) or [download a wheel from GitHub Releases](https://github.com/hrishiwastaken/chempal/releases).

## Accelerated rendering

From an editable install of this checkout, use the ChemPal launcher with an existing Manim scene. Plain Manim scenes can use the same renderer without importing ChemPal. The usual `python -m manim` command keeps its original behavior.

```sh
python -m chempal --gpu-info
python -m chempal render --fast -qh examples/interactions.py Overlap
python -m chempal render --fast -qh examples/reactions.py Substitution
```

The launcher prints the OpenGL device, checks that it can draw a bond, and exports to the usual Manim media directory. It uses Cairo when hardware OpenGL 3.3 is unavailable or fails initialization. Use `--renderer cairo` for Cairo-specific scenes, or `--renderer opengl` to require OpenGL. Scene errors still surface normally.

On a dual-GPU Windows laptop, check the device printed by `--gpu-info`. To request the dedicated GPU, open [Settings → System → Display → Graphics](https://support.microsoft.com/en-us/windows/hardware/display-graphics/optimizations-for-windowed-games-in-windows-11), add the Python executable printed by that command, and select **Options → High performance**. Save and run `--gpu-info` again to verify the active device. ChemPal leaves system preferences unchanged.

### Choose an export mode

For a fresh, long MP4 export, use `--fast`. This disables Manim's partial movie cache and keeps a single encoder open across animation steps. ChemPal tries NVIDIA NVENC, Intel Quick Sync, then CPU x264. The terminal reports the encoder that actually opened. Rendering and encoding can use different devices. Use `--encoder libx264`, `--encoder h264_qsv` or `--encoder h264_nvenc` to require a particular encoder. Explicit selection implies `--fast` and fails if that encoder cannot start.

For repeated edits, omit `--fast` to reuse Manim's cached clips with CPU x264 encoding. Manim's `--disable_caching` also enables single-pass export for eligible movies. Separate section exports, transparency and formats other than MP4 keep Manim's normal segmented output. Hardware encoders use their own quality controls, so file sizes and compression artifacts can vary.

### What runs on the GPU

The renderer keeps vertex and index buffers on the GPU. For compatible fades and straight-path transforms it uploads the start and end geometry once and interpolates in a vertex shader. This helps most when moving many objects together. Manim still constructs the scene and commits the final object state. Custom animations, live updaters, camera motion, incompatible geometry and mixed timings use Manim's frame updates. OpenGL also batches each atomic orbital into a single mesh and reuses stationary background layers.

For opaque MP4 output on OpenGL 4.3 with a compatible Manim writer, a compute shader converts frames to YUV420p or NV12. Two buffers let conversion of the next frame overlap transfer of the previous one. This transfers 1.5 bytes per pixel instead of 4. The converter requires a width divisible by 8 and an even height, including standard 720p, 1080p and 4K sizes. Other sizes use standard frame transfer. Use `--no-compute` to disable conversion while keeping GPU drawing.

Cairo can be faster for short or text-heavy scenes. Stroke edges, transparency and layer ordering can look different across renderers. Compare fresh renders at the same resolution and frame rate with `--disable_caching` and use separate output directories.

```sh
python -m chempal render -qh --fps 30 --disable_caching --media_dir media/gpu examples/interactions.py Overlap
python -m chempal render -qh --fps 30 --disable_caching --media_dir media/cpu --renderer cairo examples/interactions.py Overlap
```

Run `python -m benchmarks.compare_transforms` in the checkout to compare Manim's normal OpenGL frame updates with GPU interpolation on 231 moving dots. Both trials share one OpenGL context and the same encoding settings. The script times each 60-frame render and checks the decoded frame count. It excludes Python startup and context creation.

## Render the included examples

These commands run from the repository root with ChemPal 0.3.0 or newer.

| Mechanism | Render command | Scope |
| --- | --- | --- |
| SN2 | `python -m manim -qm examples/reactions.py Substitution` | Backside attack on methyl bromide. [OpenStax](https://openstax.org/books/organic-chemistry/pages/11-2-the-sn2-reaction) |
| E2 | `python -m manim -qm examples/organic_mechanisms.py E2Elimination` | Ethoxide promotes elimination from 2-bromopropane. The drawing shows the reacting hydrogen and bromine in an anti-periplanar arrangement. [OpenStax](https://openstax.org/books/organic-chemistry/pages/11-8-the-e2-reaction-and-the-deuterium-isotope-effect) |
| Cannizzaro | `python -m manim -qm examples/organic_mechanisms.py Cannizzaro` | Benzaldehyde disproportionation with hydride transfer between the two partners. [OpenStax](https://openstax.org/books/organic-chemistry/pages/19-12-biological-reductions) |
| Aldol addition | `python -m manim -qm examples/organic_mechanisms.py AldolAddition` | A carbon-centered ethanal enolate contributor adds to ethanal, followed by protonation to form the β-hydroxy aldehyde. [OpenStax](https://openstax.org/books/organic-chemistry/pages/23-1-carbonyl-condensations-the-aldol-reaction) |

More examples cover [redox, radicals, and equilibrium](https://github.com/hrishiwastaken/chempal/blob/main/examples/reactions.py), [stereochemistry and ligand attachment](https://github.com/hrishiwastaken/chempal/blob/main/examples/geometry.py), [crystal fields and spectra](https://github.com/hrishiwastaken/chempal/blob/main/examples/electronic.py), and [electronic effects and hydration](https://github.com/hrishiwastaken/chempal/blob/main/examples/interactions.py).

## Development

Clone the repository and use an editable install. Run the following commands in PowerShell from the checkout.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\python.exe -m manim -qm examples/reactions.py Substitution
```

Manim writes that video to `media/videos/reactions/720p30/Substitution.mp4`. Use `-ql` for fast previews, `-qh` for 1080p or `-a` in place of the scene name for every example. To run the tests, use `.\.venv\Scripts\python.exe -m pytest -q`.

When reporting a problem, include a small reproducible scene and the versions of Python, ChemPal, and Manim you used. [GitHub issues](https://github.com/hrishiwastaken/chempal/issues)

## First mechanism

Save this as `demo.py` and render with `python -m manim -qm demo.py ProtonTransfer` using the environment where you installed ChemPal.

```python
from manim import Scene
from chempal import Molecule, ReactionPlayer, presets


class ProtonTransfer(Scene):
    def construct(self):
        reagents = (
            Molecule()
            .atom("base", "NH₃", (-3.4, 0), pairs=["R"])
            .atom("h", "H", (0.4, 0))
            .atom("cl", "Cl", (2.3, 0), pairs=["U", "R", "D"])
            .bond("h", "cl")
        )
        accept = (
            presets.proton_transfer("base", "h", "cl", label="Ammonia accepts a proton")
            .move("h", (-1.5, 0))
            .move("cl", (3.1, 0))
        )
        player = ReactionPlayer(self, reagents, scale=1.25)
        player.draw().highlight("base").step(accept, hold=2)
```

Use `player.play(step1, step2, step3)` for a sequence. Use `player.show()` for an instant start, `player.clear()` to fade out the current diagram and caption, and `player.state` to inspect the current structure. The original input stays unchanged. Call `step.apply(molecule)` to inspect the product without rendering.

## Build a diagram

| Task | API |
| --- | --- |
| Add a labeled atom or group | `m.atom("o1", "O", (0, 0), charge=-1, pairs=["L", "U", "D"])` |
| Draw an implicit carbon | `m.atom("c1", "", (1.5, 0))` |
| Add an unpaired electron | `m.edit("o1", radicals=["R"])` |
| Set bond order | `m.bond("c1", "o1", order=2)` |
| Choose a single bond style | `style="solid"`, `"dashed"`, `"wedge"`, `"hashed"` or `"dative"` |
| Draw a skeletal ring | `Molecule().ring("abcdef", orders=[2, 1] * 3)` |
| Add a fragment | `m.add(fragment, offset=(3, 0), prefix="right_")` |
| Attach and bond a group | `m.attach("c1", "h1", "H", angle=120, length=1.25)` |
| Fuse a ring along an existing bond | `m.fuse("a", "b", ["g", "h", "i"], side="auto")` |
| Move one disconnected fragment | `m.shift_component("leaving_group", (2, -0.5))` |
| Style a scene | `ReactionPlayer(self, m, theme=Theme(electron="#FFD478"), offset=(0, -0.3), scale=1.1)` |

Coordinates use Manim units. Angles are counterclockwise from the positive x axis. Use degrees or `R UR U UL L DL D DR`. The `charge_at` option moves a charge away from a nearby bond or lone pair. A wedge widens from the first atom to the second. A dative arrow points toward the second atom.

`ring()` places the first ID at `start_angle` and continues counterclockwise. The older `rotation` option also sets the starting angle. `fuse()` keeps the shared bond and walks from `bond_b` through the new IDs back to `bond_a`. Its default picks the side with more clearance from existing atoms. Set `side="left"` or `side="right"` relative to the direction from `bond_a` to `bond_b`. Optional `orders` apply to the new edges in traversal order.

### Automatic lone pairs and charges

Use `pairs=2` for two automatic lone pairs and `charge_at="auto"` to place a visible formal charge. ChemPal finds open angular gaps around bonds, nearby atoms, and existing electron marks whenever it draws a structure or reaction intermediate. You can mix fixed and automatic lone pairs with `pairs=("U", "auto")`. The angular layout is a heuristic for 2D diagrams, so use explicit angles when you need exact placement.

`pair("o")` selects the first automatic lone pair. Use `pair("o", index=1)` for the second and `pair("o", "U")` for a fixed pair. As the target of `transfer()`, `pair("o")` creates a new automatic pair. Pair counts and formal charge stay under your control through the atom definitions and transfers.

## Choose a preset

Import `presets` from `chempal`. Each function returns a customizable `Step` and accepts an optional `label`.

| Preset | Effect |
| --- | --- |
| `donation(donor, acceptor)` | Move a lone pair into a new or existing bond |
| `heterolysis(a, b)` | Move one bonding pair onto b |
| `displacement(donor, center, leaving)` | Form one bond and reduce the order of another |
| `proton_transfer(base, hydrogen, acid)` | Transfer an explicitly labeled proton |
| `homolysis(a, b)` | Split a bonding pair into two radicals |
| `coupling(a, b)` | Combine two radicals into a shared pair |
| `redox(donor, acceptor, electrons=1)` | Transfer implicit electrons and change formal charges |

The first four presets assume left-to-right layouts. Use `from_side` for the donating pair and `to_side` for the receiving pair where applicable. Homolysis and coupling take `sides=("R", "L")`. Adjust curvature with `bend` for one arrow or `bends` for two. Positive bend curves to the left of the direction of travel.

## Author your own steps

Here is the same proton transfer expressed as simultaneous electron movements.

```python
from chempal import Step, atom, bond, pair

accept = (
    Step("Ammonia accepts a proton")
    .transfer(pair("base", "R"), bond("base", "h"), aim_at=atom("h"))
    .transfer(bond("h", "cl"), pair("cl", "L"), bend=0.65)
    .move("h", (-1.5, 0))
    .move("cl", (3.1, 0))
)
```

- `pair(id, direction)`, `radical(id, direction)`, `bond(a, b)` and `atom(id, direction=None)` specify endpoints. An atom endpoint represents implicit electrons. Use a pair or radical endpoint to change visible dots.
- `transfer()` moves two electrons by default. Set `electrons=1` for a fishhook. Two single-electron transfers can split or form one bond in the same step. Set `aim_at` to direct the arrowhead independently of the resulting electron location.
- `arrow()` draws a flow without changing the structure. It accepts the same `aim_at` and `label` options as `transfer()`. Combine it with explicit edits when needed.
- Explicit changes run after automatic transfers, in the order you add them. Use `.move_relative("h", "c", angle=120)` to move an existing atom. Use `.shift_component("leaving", (2, 0))` after a bond breaks to translate the fragment containing `leaving`.
- The player accepts `draw_time`, `travel_time`, `change_time`, `arrow_hold` and `hold` in seconds on `step()` and `play()`. Pass `captions=False` to the player for your own text.
- Use `player.diagram.elements["o1"]` for an element group or `player.diagram.anchor(pair("o1", "U"))` for its lone-pair position. Fetch fresh references after each step.

### Teach one arrow at a time

Pass `stagger=True` to show the arrows in order while keeping the starting structure on screen. Earlier arrows remain visible until ChemPal animates the shared product. Set `arrow_hold` for the pause after each preview. Supplying a per-arrow `label` enables sequential playback by default. Set `stagger=False` to play arrows simultaneously and show the step caption only.

```python
addition = (
    Step("Carbonyl addition")
    .transfer(pair("donor"), bond("donor", "c"), aim_at=atom("c"),
              label="The lone pair attacks carbon")
    .transfer(bond("c", "o"), pair("o"), label="The π electrons move onto oxygen")
)
player.step(addition, stagger=True, arrow_hold=1.0)
```

See [the mechanism authoring examples](https://github.com/hrishiwastaken/chempal/blob/main/examples/mechanism_authoring.py) for a runnable carbonyl addition and fused-ring diagram.

### Mechanism API signatures

```python
# Molecule methods
atom(name, symbol, pos=(0, 0), **kwargs)  # charge=0, pairs=(), radicals=(), charge_at="UR", color=None
bond(a, b, order=1, style="solid")
edit(name, **changes)
unbond(a, b)
shift(offset, names=None)
add(other, offset=(0, 0), prefix="")
relative_position(anchor_id, *, angle="R", length=1.5)
attach(anchor_id, new_id, label, *, angle="R", length=1.5,
       order=1, style="solid", **atom_options)
move_relative(name, anchor_id, *, angle="R", length=1.5)
ring(names, center=(0, 0), radius=1.35, rotation=0, symbol="", orders=None,
     *, start_angle=None)
fuse(bond_a, bond_b, new_ids, *, side="auto", symbol="", orders=None)
component(seed_id)
shift_component(seed_id, offset)

# Sites and steps
atom(name, at=None)  # module-level site function
pair(name, at="auto", *, index=0)
radical(name, at)
bond(a, b)  # module-level site function
Step(label="")
Step.transfer(source, target, electrons=2, bend=0.8, color=None, *, aim_at=None, label="")
Step.arrow(source, target, electrons=2, bend=0.8, color=None, *, aim_at=None, label="")
Step.edit(name, **changes)
Step.move(name, pos)
Step.move_relative(name, anchor_id, *, angle="R", length=1.5)
Step.shift(names, offset)
Step.shift_component(seed_id, offset)
Step.bond(a, b, order=1, style="solid")
Step.unbond(a, b)
Step.apply(before)

# Drawing and playback. DEFAULT is ChemPal's built-in Theme instance.
Diagram(mol, *, theme=DEFAULT, scale=1.0, offset=(0, 0))
Element(symbol, *, pairs=(), radicals=(), charge=0, charge_at="UR", color=None, theme=DEFAULT)
ElectronArrow(start, end, electrons=2, bend=0.8, *, theme=DEFAULT, color=None)
ReactionArrow(condition="", *, reversible=False, length=2.1, theme=DEFAULT)
ReactionPlayer(scene, molecule, *, theme=DEFAULT, offset=(0, 0), scale=1.0, captions=True)
ReactionPlayer.draw(run_time=1.6)
ReactionPlayer.show()
ReactionPlayer.highlight(*names, run_time=0.8)
ReactionPlayer.step(step, *, draw_time=0.65, travel_time=0.85, change_time=0.85,
                    hold=0.55, effects=(), stagger=None, arrow_hold=0.65)
ReactionPlayer.play(*steps, **timing)
ReactionPlayer.clear(run_time=0.5)
```

## Standalone Manim objects

Use these in a regular Manim scene. A ChemPal `draw()` returns a Manim animation, so you can pass it to `Scene.play()`, `AnimationGroup` or `Succession` alongside native animations. You can then move or fade the same mobject with `.animate` or `FadeOut`.

```python
from manim import Create, FadeOut, Square, LEFT, RIGHT, UP
from chempal import Element

oxygen = Element("O", pairs=["U", "D"]).shift(RIGHT)
marker = Square().shift(LEFT)
self.play(oxygen.draw(), Create(marker))
self.play(oxygen.animate.shift(UP), marker.animate.rotate(0.4))
self.play(FadeOut(oxygen), FadeOut(marker))
```

`ReactionPlayer.step()` calls `scene.play()` internally. Call it between your other animations. Scene-level shifts, rotations and scaling of `player.diagram` carry through its reaction steps. The player owns the diagram's parts, so obtain fresh atom and bond references after each step.

```python
from chempal import Element, ElectronArrow, Equation, EnergyProfile

oxygen = Element("O", pairs=["U", "D"], radicals=["L", "R"])
self.play(oxygen.draw())

arrow = ElectronArrow((-3, 1), (-0.5, 0), electrons=1, bend=0.6)
self.play(arrow.draw())
```

```python
eq = Equation(["N₂", "3 H₂"], "2 NH₃", condition="Fe", reversible=True)
self.play(eq.draw())
```

```python
curve = EnergyProfile([0, 4, 0, 3, -2], ["A", "TS 1", "B", "TS 2", "C"])
self.play(curve.draw())
self.play(curve.trace(), run_time=4)
```

`Diagram`, `ElectronDots`, `ChemicalBond` and `ReactionArrow` are also available individually. See [the example scenes](https://github.com/hrishiwastaken/chempal/blob/main/examples/reactions.py) for substitution, ionic redox, a two-step radical cycle, an energy profile and an equilibrium equation.

## Stereochemistry and geometry

The [geometry scenes](https://github.com/hrishiwastaken/chempal/blob/main/examples/geometry.py) run in an ordinary Manim `Scene`. Choose a rotation or reflection in three dimensions. ChemPal projects the coordinates onto the screen, uses depth to draw nearer bonds thicker and keeps labels upright. Coordinates along positive z point toward the viewer.

```python
from chempal import Inversion, MolecularGeometry, alkene, bent_domains, rotation

model = Inversion("C", ["H", "CH₃", "D"], incoming="Nu", leaving="X")
self.add(model)
self.play(model.invert(to=0.5), run_time=2)
self.wait()
self.play(model.invert(), run_time=2)
```

The three retained bonds stay at constant length and sweep through a coplanar midpoint. Bond opacity shows the incoming and departing groups exchanging roles. The [OpenStax SN2 discussion](https://openstax.org/books/organic-chemistry/pages/11-2-the-sn2-reaction) describes this trajectory. Pausing at the transition state is a teaching aid. To play the concerted motion continuously, use one `self.play(model.invert())` from the initial state.

| Goal | API |
| --- | --- |
| Place a stereocenter | `m = MolecularGeometry("C", ["H", "Br", "Cl", "F"]).at([-3, 0, 0])` |
| Make its mirror image | `other = m.mirrored().at([3, 0, 0])` |
| Rotate the model | `self.play(m.turn(90, axis=(0, 1, 0)))` |
| Label the configuration | `m.descriptor([1, 2, 3, 0])` with indices in descending Br, Cl, F, H priority |
| Draw E and Z arrangements | `Diagram(alkene(["Cl", "H"], ["Cl", "H"], same_side=False))` |

Supply your own [CIP priority order](https://openstax.org/books/organic-chemistry/pages/5-5-sequence-rules-for-specifying-configuration). For E/Z, put the higher-priority substituent first on each carbon. The descriptor uses the ordered geometry. It does not assign priorities or predict optical rotation.

### Moving bonds and lone pairs

```python
water = MolecularGeometry("O", ["H", "H", "LP", "LP"],
                          bent_domains(109.47), view=rotation((0, 1, 0), 30))
self.add(water, water.angle_display(0, 1))
self.play(water.morph(bent_domains(104.5, 114)), run_time=3)
```

Use `LP` for a lone pair. The readout shows the 3D angle in degrees. A projected arc can look narrower on screen. The H–O–H angle follows the [VSEPR example](https://chem.libretexts.org/Courses/East_Tennessee_State_University/CHEM_4110%3A_Advanced_Inorganic_Chemistry/03%3A_Simple_Bonding_Theories/3.02%3A_The_Shapes_of_Molecules_%28VSEPR_Theory%29_and_Orbital_Hybridization). The lone-pair axes and their separation are schematic.

`directions(shape)` accepts `linear`, `trigonal_planar`, `tetrahedral`, `trigonal_bipyramidal`, `square_planar`, `square_pyramidal`, `octahedral` or a list of custom 3D vectors. Use `m.morph(new_shape)` for a fixed number of sites. Create animations in sequence so each one starts from the preceding geometry.

## Hybridization, ligand attachment and crystal fields

See [electronic.py](https://github.com/hrishiwastaken/chempal/blob/main/examples/electronic.py) for full scenes. Play `self.play(h.generate())` after adding `h = Hybridization("sp3")` to transform s and p lobes into hybrid orbitals. Supported inputs are `sp`, `sp2` and `sp3`. The lobe drawings show the axes and phases schematically.

```python
from chempal import CoordinationSphere, CrystalField, Hybridization

sphere = CoordinationSphere("Co³⁺", ["NH₃"] * 6, approach=1.45).at([-3.6, 0, 0])
field = CrystalField("octahedral", electrons=6, high_spin=False).shift([3, 0, 0])
self.add(sphere, field)
self.play(sphere.attach(stagger=0.1), field.split(), run_time=3)
self.play(field.fill(), run_time=2)
```

Use `attach(0, 2)` or `detach(1)` for selected ligands. Omit indices to move every ligand. In the default octahedral layout the opposite pairs are (0, 2), (1, 3) and (4, 5). Supply individual labels to show cis/trans or fac/mer arrangements. The [cobalt example](https://chem.libretexts.org/Courses/Calvin_University/Chem_230%3A_Essential_Inorganic_Chemistry/06%3A_Molecular_Orbital_Theory/6.14%3A_Spectrochemical_Series_for_Metal_ions) uses low-spin d⁶.

`CrystalField` accepts `octahedral`, `tetrahedral` or `square_planar` and 0–10 electrons. Choose `high_spin` explicitly when needed. The default is high spin for tetrahedral and low spin otherwise. The [splitting patterns](https://chem.libretexts.org/Bookshelves/General_Chemistry/Book%3A_General_Chemistry%3A_Principles_Patterns_and_Applications_%28Averill%29/22%3A_The_d-Block_Elements/22.05%3A_Crystal_Field_Theory) use relative energy levels. Square-planar ordering is one illustrative case.

## Electronic spectra

```python
from chempal import AbsorptionSpectrum, Band, ElectronicTransition

bands = [Band("LMCT", 310, 31, 1), Band("MLCT", 466, 39, 0.65), Band("d-d", 675, 43, 0.12)]
chart = AbsorptionSpectrum(bands).shift([2.5, 0, 0])
transition = ElectronicTransition("LMCT").shift([-4, 0, 0])
self.play(chart.draw())
self.add(transition)
self.play(transition.excite())
```

`Band(kind, wavelength, sigma, height)` defines a Gaussian with center and standard deviation in nm and relative height. `chart.absorbance(nm)` sums the contributions. All sample bands are illustrative. They do not represent a measured compound. The [transition conventions](https://chem.libretexts.org/Bookshelves/Physical_and_Theoretical_Chemistry_Textbook_Maps/Supplemental_Modules_%28Physical_and_Theoretical_Chemistry%29/Spectroscopy/Electronic_Spectroscopy/Metal_to_Ligand_and_Ligand_to_Metal_Charge_Transfer_Bands) distinguish ligand-to-metal, metal-to-ligand and metal-centered excitation. The d–d cartoon uses octahedral levels.

## Electronic effects and intermolecular contacts

Overlays take a `Diagram`, `player.diagram` or `MolecularAssembly`. They follow atom positions as you move the underlying diagrams. Show one with `self.play(effect.draw())` and remove it with `FadeOut(effect)`. Use the optional `effects=[...]` argument to `player.step()` to show overlays through a single reaction step. Each effect is a visual annotation. The `Step` still controls changes to bonds, charges and electron occupancy.

| Class | Use |
| --- | --- |
| `Dipole(diagram, positive, negative)` | Crossed-tail chemical dipole arrow with partial charges. Use `strength=0` and play `.polarize()` to show dipole formation. |
| `InducedDipole(diagram, near, far, inducing_sign=1)` | A positive neighbor draws the target's electron density toward its near end. Use `inducing_sign=-1` for the reverse orientation. Animate `.polarize(to=0.8)`. |
| `HydrogenBond(diagram, hydrogen, acceptor)` | Dotted contact from the donor's H to the acceptor. |
| `Contact(diagram, first, second, label="Ion–dipole")` | Generic dotted marker between live sites for noncovalent interactions. |
| `InductiveEffect(diagram, ["substituent", "neighbor", "site"], "-I")` | Arrows point toward the substituent for −I and away for +I. The display weakens along the path. |
| `ResonanceEffect(diagram, [(source_site, target_site)], "+R")` | Curved arrows from the donor site to the acceptor site. Pass `"-R"` for withdrawal and use `Flow` for custom bends or arrowheads. |
| `Hyperconjugation(diagram, bond("c", "h"), atom("acceptor"))` | Schematic σ → p donation. Supply a custom label and endpoints to illustrate other donor–acceptor combinations. |
| `ResonanceForms(form_a, form_b)` | Draw contributors with a double-headed arrow. Call `.hybrid()` to show dashed delocalization and partial charge marks based on the supplied weights. |

The signs follow the [IUPAC substituent conventions](https://goldbook.iupac.org/terms/view/E01996/plain). Choose the donor and acceptor explicitly for each curved arrow. The attenuation, partial charges and density dots are qualitative illustrations. See the [OpenStax treatment of intermolecular forces](https://openstax.org/books/chemistry-2e/pages/10-1-intermolecular-forces) for hydrogen bonding and induced dipoles.

### Moving and assembling molecules

Put each fragment in a `MolecularAssembly` to address it independently. An atom ID inside an assembly has the form `"fragment.atom"`. You can keep a contact onscreen while moving either fragment with a native Manim animation or use `assembly.approach()` for a preset translation.

```python
from chempal import Contact, Diagram, MolecularAssembly, Molecule
from manim import RIGHT

water = (Molecule().atom("o", "O", pairs=["UL", "DL"])
         .atom("a", "H", (0.85, 0.95)).atom("b", "H", (0.85, -0.95))
         .bond("o", "a").bond("o", "b"))
assembly = MolecularAssembly({
    "ion": Molecule().atom("na", "Na", charge=1),
    "water": Diagram(water).shift(3 * RIGHT),
})
contact = Contact(assembly, "water.o", "ion.na", label="Ion–dipole")
self.play(assembly.draw())
self.play(contact.draw(), assembly.approach("water.o", "ion.na", distance=1.8))
```

Use `assembly.fragments["water"]` as a regular Manim mobject in `.animate`, `MoveAlongPath`, groups, or custom updaters. The [hydration and micelle examples](https://github.com/hrishiwastaken/chempal/blob/main/examples/interactions.py) use these same primitives. For micelles, the scene places the surfactant tails toward the oil and the heads toward the water. [OpenStax, Soap](https://openstax.org/books/organic-chemistry/pages/27-2-soap)

### Orbitals and electron configurations

Use `AtomicOrbital("3dz²")` for a phase-colored projection of a real angular orbital. Available shapes include s, the three p orbitals, the five d orbitals, and the seven real f orbitals. An optional `view` matrix sets the projection. The surface displays the angular shape and phase. Its radial size is controlled by `radius`. `OrbitalOverlap("pi", antibonding=True)` illustrates out-of-phase overlap by superimposing two p orbitals. [Chemistry LibreTexts, Representations of Atomic Orbitals](https://chem.libretexts.org/Courses/Northern_Michigan_University/CH_215%3A_Chemistry_of_the_Elements_Fall_2023/01%3A_Atoms_and_Electronic_Structure/1.04%3A_Representations_of_Atomic_Orbitals)

```python
from chempal import ElectronConfiguration

diagram = ElectronConfiguration("Fe", charge=2, shorthand=True)
self.play(diagram.draw())
self.play(diagram.fill())
```

`electron_configuration("Fe", charge=2)` returns a dictionary of subshell counts. The visual uses a textbook filling order with common neutral-atom exceptions and a highest-shell-first model for removing electrons. Use explicit occupations such as `ElectronConfiguration(occupations="[Ar] 3d6")` for a specified ion, excited state, or observed configuration. Superheavy defaults use the same filling rule. [OpenStax, Electron Configurations](https://openstax.org/books/chemistry-2e/pages/6-4-electronic-structure-of-atoms-electron-configurations) · [NIST, Periodic Table](https://www.nist.gov/system/files/documents/2019/07/10/nist_periodictable_june_2019-crop.pdf)

## Scope

You supply the mechanism, 2D coordinates, bond orders, electron positions and any energy values. ChemPal tracks formal charge by assigning each atom half of each bonding pair and all of its own nonbonding electrons. It checks IDs, electron-site occupancy and supported bond orders. It does not predict reactions, validate valence or balance equations. Explicit edits can override charge accounting. Keep all participating atoms in the initial structure and move or relabel them across steps. Inspect the preview for label collisions and arrow placement in crowded structures.
