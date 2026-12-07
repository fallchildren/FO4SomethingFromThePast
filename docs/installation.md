# Installation and upgrades

Follow the requirements in the [README](../README.md). This mod keeps its own
plugin identities and original quest script name for save compatibility.

## Runtime layout

```text
Data/
  fallchildrens_ncr_armor_redux.esp
  fallchildrens_ncr_armor_redux - Main.ba2
  NativeOverlays/
    ncr-visor/motion-lab.json
    ranger-interior/*.dds
    glass-fx/lens-mask.dds
  F4SE/Plugins/NativeOverlays/nightvision_sources.txt
```

The Main BA2 has exactly thirteen entries: the compiled `fcNCR_HandMeDown` quest
and `fcNCR_RecordingScene` scripts, three decal-compatible helmet meshes, seven
Redux-compatible visor materials, and the guitar music WAV. No NativeOverlays JSON, DDS or configuration belongs inside it.

The recording follows the **Radio** volume slider. Its native scene temporarily
suppresses the background score, then releases suppression when playback stops
or ends; no audio settings are changed.

The overlay manifest pins 17 loose files: the active definition, fourteen
DDS resources under `NativeOverlays/`, and two `F4SE/Plugins/NativeOverlays/`
inputs (NV source identities and the steel environment map). Shared framework
artwork is not duplicated here.

Seven materials under `materials/Armor/NVRL/` inside this mod's Main BA2 adapt
Enhanced's visor colours to Redux's helmet textures. Keep this mod's ESP after
`NVRH Enhanced.esp` so its archive wins. Remove any older loose visor material
repair overrides, which would otherwise mask the packaged fix. Default red uses Redux's diffuse,
normal and specular maps; the other colours retain Enhanced's custom diffuse
and glow maps while using Redux's normal/specular maps. This removes the
otherwise missing original F4NV helmet texture dependency (most visibly the
magenta red lenses). No original mod archive needs to be edited.

The active definition gates itself declaratively (`trigger.showWhen`/
`hideWhen`) and names framework effects through `features`, so the visor no
longer needs a script to test the camera or the menus.

This release requires NativeOverlays 3.x (minimum 3.0.0). The quest skips
creating the overlay on a missing or unsupported DLL rather than running
without camera and menu gating. Old procedural/test artwork and obsolete asset
manifests are not shipped. NativeOverlays separately supplies its DLL, API PEX,
shader, settings, licences and the two shared Toadstorm maps.

The required original armor mods supply the other equipment textures, materials
and meshes. **Enable both `ReduxRanger.esp` and `NVRH Enhanced.esp`**, along with
Tactical Night Vision, before `fallchildrens_ncr_armor_redux.esp`. All three are
required masters. Keep the original BA2 filenames; the enabled ESPs register
them automatically. This mod's Main BA2 also loads automatically.

Manual INI registration of the Redux/Enhanced archives is no longer needed.
When upgrading, remove only those four archive names from any manual archive
list you previously added; preserve other mods' entries and other INI settings.
Do not delete or replace the original ESPs with dummy plugins.

Our compatibility overrides hide all 51 original crafting recipes and initially
disable Enhanced's original placed helmet without deleting its reference.
Supporting forms remain loaded for the masters and other patches; already
collected original-mod items are not deleted or converted. The upstream mods
have no startup quests requiring a scripted shutdown. Their installed versions
should match the audited inputs documented in `config/asset-masters.json` in
source; patches that re-enable the original recipes/reference can conflict.

## NV appearance and visibility

**Fallout's stock NV is the default.** On the supported Fallout 4 1.11.240
render path, the visor draws over the graded scene and receives coloured light
from it. Nothing needs to be enabled in `settings.json`; keep diagnostics off
for normal play. If the output path cannot be validated, the framework draws
the visor at its ordinary point and leaves Fallout's NV untouched. The old
replacement world grade and its separate lens halo are not used.

The newer framework also enforces the definition's first-/third-person policy
at the native draw boundary, so first-person-only artwork does not wait for a
Papyrus event or fade to disappear in third person or camera-transition states.
Returning to an allowed camera fades the visor in over 200 ms on native frame
time. Papyrus keeps the worn instance ready in third person and no longer sends
camera-driven opacity requests; it clears old camera registrations on load.
Equipment/menu events still refresh state and schedule a one-shot 150 ms settling
recheck. Equipment ownership, menu policy, equipment-driven fades and the slow
recovery poll remain in Papyrus. Install the matching DLL and quest PEX together;
a mixed installation with an older quest script can bypass this version check.

## Upgrading

1. Back up your save and the previous version.
2. Enable the two original ESP masters as described above, then replace this
   mod's ESP, Main BA2 and supplied loose overlay resources. Keep our plugin
   filename unchanged; adding masters relocates file-relative indices, not
   local saved item/quest identities. Do not compact its FormIDs.
3. Remove/disable older **loose** `Scripts/fcNCR_HandMeDown.pex` or
   `Scripts/fcNCR_RecordingScene.pex` from this mod, including mod-manager
   overrides. Loose scripts override the newly built BA2.
   Do not remove scripts or archives belonging to other mods.
4. Restart Fallout 4 before loading the save. No quest reset, uninstall or clean
   save is intended or required.
5. For an old visor-colour install, remove/reapply the colour at a workbench so
   its colour keyword is present. Unequip/re-equip an existing helmet when
   checking the newly restored Decal slot.

Saved script/form identities, retained placements, collected facts and one-time
XP guards are preserved. The optional recording has a separate retained reference
and placement flag; it does not change the hunt's coat-plus-log completion rule.
Previously collected letters do not receive retroactive discovery XP.

## Proton and configuration conflicts

Preserve `Data/F4SE/Plugins` and `Data/Scripts` casing. On a case-sensitive
filesystem, do not create parallel `f4se/plugins` and `F4SE/Plugins` trees. If a
legacy development install uses lowercase folders, stop the game and reconcile
those folders before merging; preserve every other mod's contents. Use your
mod manager's conflict handling rather than blindly replacing symlinked trees.

If another consumer maintains `nightvision_sources.txt`, merge NCR's 56 identities
with that list instead of discarding it. NativeOverlays permits 64 identities
including its three built-ins, leaving room for five additional distinct entries.
A mod-manager overwrite winner does not automatically merge this text file.
The runtime reads settings/source identities at startup; restart after changing them.

## Locations

The following vanilla surfaces are required:

- The built-in kitchen counter in the Sole Survivor's Sanctuary house.
- The red workshop benches at Abernathy Farm and Graygarden.
- The Museum of Freedom upstairs desk beside Sturges' terminal.
- The office desk in Cambridge Police Station.
- The rented room bed in the Dugout Inn, Diamond City.
- The counter in Fort Hagen Filling Station.
- The Natick hillside house's dryer and changing table.

Overhauls that rebuild these areas, remove references, or move supporting surfaces
need a dedicated patch. Load order alone will not restore a removed surface.
Ordinary settlement building is not inherently incompatible, but built objects
can obscure or obstruct a letter. Mods adding separate worldspaces or distant
territory are not inherently incompatible.
