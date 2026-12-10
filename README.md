# Something from the Past

A courier's trail across the Commonwealth, leading to NCR Veteran Ranger armour,
a helmet and the belongings left behind in Natick Banks.

Built on **NCR Veteran Ranger – Redux** and **Ranger Helmet Enhanced**, with:

- Seven discoverable letters and a courier's log, with an optional trail that can
  be joined in any order.
- Independent helmet paint, visor tint and lighting, ballistic weave, and the
  original Enhanced helmet decal choices.
- Layered helmet interiors using **NativeOverlays**: movement inertia, lighting,
  glass, weather-driven rain and breathing condensation.
- Tactical Night Vision colour matching the selected visor tint, with native
  replacement grading behind the glass when NativeOverlays is available.
- **A Courier's Recording**: a little handmade guitar music on a holotape beside
  the log, played through the game's normal holotape speaker distortion, with
  background score suppression during playback.

## Requirements and installation

1. Install [Tactical Night Vision](https://www.nexusmods.com/fallout4/mods/58710).
   Its plugin is a master and must load before `fallchildrens_ncr_armor_redux.esp`.
2. Install [NCR Veteran Ranger – Redux](https://www.nexusmods.com/fallout4/mods/92572)
   and [Ranger Helmet Enhanced](https://www.nexusmods.com/fallout4/mods/41629),
   including their original ESPs and BA2 archives. **Enable `ReduxRanger.esp`
   and `NVRH Enhanced.esp` before this mod.** They are required masters, so their
   archives load normally—no manual BA2 registration is needed.
3. For the helmet-interior effects, install
   [NativeOverlays](https://github.com/fallchildren/FO4NativeOverlays) separately,
   with its matching F4SE and Address Library. **3.1.1 is recommended** for
   smoother outdoor visor shadows and more reliable helmet switching; the
   existing NativeOverlays 3.x compatibility gate is unchanged.
   A missing or incompatible NativeOverlays DLL disables only the overlay
   integration, not the hunt, item placement, rewards or helmet gameplay.
4. Install this release with your mod manager, or merge its top-level `Data/`
   folder into the Fallout 4 game directory. Do not create `Data/Data`.
5. Enable `fallchildrens_ncr_armor_redux.esp` and launch through F4SE.

**Keep the supplied overlay JSON, DDS and NV-source configuration loose.** They
cannot be moved into a BA2. The Main BA2 contains the quest and recording scripts,
three helmet compatibility meshes and the music; it loads automatically with this mod's ESP.
The NativeOverlays DLL, shader, API PEX and shared rain maps are a separate download.
The visor is first-person only and hides in scope view, workshop mode, item
examination, and character customization.

Original crafting recipes and the Enhanced plugin's placed helmet are suppressed
by compatibility overrides; our hunt and merged equipment remain the active path.
Existing original-mod items are not stripped from saves.

For upgrades, old loose scripts, case-sensitive Proton installations and shared
NV configuration, see the **[installation guide](docs/installation.md)**.

## The hunt

Start at the built-in kitchen counter in the Sole Survivor's Sanctuary house,
or join the trail at any of its letters. Earlier clues are optional: later finds
will not send you backwards. Each letter awards 10 XP once; collecting the coat
and log completes the hunt and awards 100 XP once. The helmet and music tape are
optional and do not change those completion requirements.

The Natick belongings are loose objects: equipment on the hillside house's dryer,
the log and recording on the changing table, and a shovel beside the machines.
Existing placed or collected items are not intentionally moved or replenished.
Completed saves can acquire the new recording when the Natick scene next loads.

## Compatibility

The hunt uses vanilla placement surfaces in Sanctuary, Abernathy Farm,
Graygarden, the Museum of Freedom, Cambridge Police Station, the Dugout Inn,
Fort Hagen Filling Station and the Natick hillside house.

**Location overhauls that remove, move or replace those surfaces need a
compatibility patch.** Scripted placement avoids cell/worldspace overrides;
it does not make redesigned locations compatible. Player-built objects can also
cover the items. See the [installation guide](docs/installation.md).

The armor workbench's **Decal** slot offers all 13 original choices, including
**Decal None**, independently of paint, tint and lights.

For interior materials, reflections and current lighting limitations, see
[helmet materials](docs/helmet-materials.md).

## Source and building

See **[build and packaging](docs/building.md)** for the pinned dependencies,
source layout and release commands. Packaging keeps overlay resources loose and
verifies their approved hashes; no game installation is needed to build a release.

## Credits

- [Killusionary](https://www.nexusmods.com/fallout4/users/167456933) — NCR Veteran
  Ranger – Redux.
- [JohnnyBlade](https://www.nexusmods.com/fallout4/users/2980268) — Ranger Helmet
  Enhanced, including the decal system.
- The Tactical Night Vision, F4SE and CommonLibF4 teams.
- Toadstorm for the glass/rain texture resources.
