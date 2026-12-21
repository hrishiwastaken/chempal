# ChemPal

ChemPal is a Manim Community toolkit for Lewis structures, reaction mechanisms, projected 3D stereochemistry, coordination compounds and spectroscopy. Give atoms stable IDs, draw the starting structure, then play reaction steps. Flows in one step happen together. The product of one step becomes the input to the next.

## Quick start

Use Python 3.11 or newer. The example videos were tested on Python 3.12 with Manim Community 0.20.1 and the Cairo renderer. Labels use Pango text and Unicode, so the included scenes do not need LaTeX.

To install from the release wheel, run this from the project folder.

```powershell
python -m pip install dist/chempal-0.1.0-py3-none-any.whl
```

For development and running the bundled examples, install in editable mode. Skip the first command if you already have a virtual environment.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\python.exe -m manim -qm examples/reactions.py Substitution
```

Manim writes that video to `media/videos/reactions/720p30/Substitution.mp4`. Use `-ql` for fast previews, `-qh` for 1080p or `-a` in place of the scene name for every example. To run the tests, use `.\.venv\Scripts\python.exe -m pytest -q`.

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
| Style a scene | `ReactionPlayer(self, m, theme=Theme(electron="#FFD478"), offset=(0, -0.3), scale=1.1)` |

Coordinates use Manim units. Angles are counterclockwise from the positive x axis. Use degrees or `R UR U UL L DL D DR`. The `charge_at` option moves a charge away from a nearby bond or lone pair. A wedge widens from the first atom to the second. A dative arrow points toward the second atom.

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
- `arrow()` draws a flow without changing the structure. Combine it with explicit `.edit()`, `.bond()`, `.unbond()`, `.move()` and `.shift(["id1", "id2"], (dx, dy))` changes. Explicit changes run after automatic transfers.
- The player accepts `draw_time`, `travel_time`, `change_time` and `hold` in seconds on `step()` and `play()`. Pass `captions=False` to the player for your own text.
- Use `player.diagram.elements["o1"]` for an element group or `player.diagram.anchor(pair("o1", "U"))` for its lone-pair position. Fetch fresh references after each step.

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

`Diagram`, `ElectronDots`, `ChemicalBond` and `ReactionArrow` are also available individually. See [the example scenes](examples/reactions.py) for substitution, ionic redox, a two-step radical cycle, an energy profile and an equilibrium equation.

## Stereochemistry and geometry

The [geometry scenes](examples/geometry.py) run in an ordinary Manim `Scene`. Choose a rotation or reflection in three dimensions. ChemPal projects the coordinates onto the screen, uses depth to draw nearer bonds thicker and keeps labels upright. Coordinates along positive z point toward the viewer.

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

See [electronic.py](examples/electronic.py) for full scenes. Play `self.play(h.generate())` after adding `h = Hybridization("sp3")` to transform s and p lobes into hybrid orbitals. Supported inputs are `sp`, `sp2` and `sp3`. The lobe drawings show the axes and phases schematically.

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

## Scope

You supply the mechanism, 2D coordinates, bond orders, electron positions and any energy values. ChemPal tracks formal charge by assigning each atom half of each bonding pair and all of its own nonbonding electrons. It checks IDs, electron-site occupancy and supported bond orders. It does not predict reactions, validate valence or balance equations. Explicit edits can override charge accounting. Keep all participating atoms in the initial structure and move or relabel them across steps. Inspect the preview for label collisions and arrow placement in crowded structures.
