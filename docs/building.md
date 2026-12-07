# Build and packaging

Requires Git, Make, Python 3, curl and 7-Zip. Clone recursively or let Make
initialize the pinned submodules. Packaging does not require Fallout 4, an ESP
editor, a native compiler, or an audio encoder.

```sh
make                          # tests, compile, verify and package
make pex                      # compile quest and recording-scene PSL
make test                     # source/asset/plugin/archive regressions
make package VERSION=1.2.0-rc1  # explicit candidate; no tag created
make version                  # Git-derived version
```

Output: `dist/somethingfromthepast-<version>.7z`, with a top-level `Data/` folder.

## Inputs

- `Data/fallchildrens_ncr_armor_redux.esp` is the canonical finished plugin.
- `scripts/fcNCR_HandMeDown.psl` is the complete source, including placements and
  the guarded owned-instance overlay bridge. Its saved name is unchanged.
- `scripts/fcNCR_RecordingScene.psl` scopes background-score suppression to the
  tape's native scene, releasing it on stop/end and reconciling it after loading.
- `Data/NativeOverlays` and the NCR NV identity list are loose runtime inputs.
  `config/overlay-assets.json` records their exact sizes and SHA-256 hashes.
- `Data/materials/Armor/NVRL` contains seven Enhanced visor material overrides
  with length-prefixed F4NV helmet paths redirected to Redux textures. Custom
  colour/glow maps and the other material settings are preserved.
- `Data/Meshes/fcNCR` contains the three finished decal compatibility NIFs.
- `Data/Sound/FX/fcNCR/courier-recording.wav` is the finished mono 44.1 kHz,
  16-bit PCM music. Playback uses a native music-holotape radio scene and
  a private copy of `SOMDialogue2D_Holotape`, not a Papyrus `PlaySound` or a
  narrated voice chain.
- `diary/*.md` contains the text sources; changing one does not automatically
  edit the finished BOOK/TERM records.

F4SE headers and fo4tools are pinned submodules. NCR requires the
**3.x** `NativeOverlays.psc` declarations with material ABI3. No framework
binary or runtime is built or redistributed by this package. Generated Papyrus headers
live under `build/headers/`.

Make downloads the pinned Jezebel release and checks its published SHA-256.
Override `JEZEBEL=/path/to/jezebel`, `HEADERS=...` or `FO4TOOLS_ROOT=...` explicitly
for local validation. No sibling checkout is selected implicitly.

## Packaging boundary

Make stages 17 loose overlay/configuration assets and two top-level files
(ESP and Main BA2). Visor materials belong in the BA2, not as loose overrides.
The GNRL version-1 Main BA2 contains exactly:

```text
Scripts/fcNCR_HandMeDown.pex
Scripts/fcNCR_RecordingScene.pex
Meshes/fcNCR/ReduxHelmetDecals.nif
Meshes/fcNCR/ReduxHelmetDecalsF.nif
Meshes/fcNCR/ReduxHelmetDecalsGO.nif
Sound/FX/fcNCR/courier-recording.wav
materials/Armor/NVRL/NVRVisorGlow_DefaultRed.bgsm
materials/Armor/NVRL/NVRVisorGlow_Blue.bgsm
materials/Armor/NVRL/NVRVisorGlow_Bright.bgsm
materials/Armor/NVRL/NVRVisorGlow_Green.bgsm
materials/Armor/NVRL/NVRVisorGlow_Orange.bgsm
materials/Armor/NVRL/NVRVisorGlow_Purple.bgsm
materials/Armor/NVRL/NVRVisorGlow_Yellow.bgsm
```

`tools/verify_archive.py` extracts and byte-compares all thirteen entries, rejecting
additional files. It also uses `tools/verify_decal_meshes.py` to check typed
shape/shader links, including each shader's texture-set target; successful NIF
opening or matching geometry alone is not sufficient. `tools/verify_overlays.py`
checks the exact loose allowlist,
approved hashes, JSON references, and separately supplied framework maps. The
final archive is integrity-tested with 7-Zip. `tools/verify_visor_materials.py`
checks the seven BGSMs in both the source tree and the extracted BA2,
including their length-prefixed texture paths and preserved custom colours.

## Content authoring

These tools edit the canonical plugin only when invoked explicitly; they are not
part of `make package`:

- `tools/restore_helmet_decals.py` imports the original 13 decal choices and
  grafts their matching male/female/world surfaces onto Redux-compatible NIFs.
  It requires explicit paths to the Enhanced ESP/Main BA2 and Redux Main BA2,
  refuses occupied form IDs, and preserves Redux's original geometry and binds.
- `tools/add_recording.py --master /path/to/Fallout4.esm` adds the optional music
  tape using the vanilla Easy City Downs music-holotape pattern. It refuses
  occupied IDs. The scene is a child of the vanilla HolotapesQuest, allowing
  playback independently of our hunt's completion. `--update-audio` updates an
  existing tape's audio configuration without changing its saved identities.

The recording uses local NOTE/SCEN/SNDR IDs `C80`/`C81`/`C82`, a private
music-blocker MUSC at `C83`, and a private holotape output SOPM at `C84`.
Both sound-descriptor and output-model attenuation are zero, removing the
bugle's 12.78 dB and shared holotape output's 6.17 dB reductions only for this
recording. The shared vanilla output and its effect chain remain untouched.

The guitar playback master targets -16 LUFS with a -2 dBTP ceiling, rather than
simply amplifying its near-full-scale transients into clipping. It measures
approximately -16.25 LUFS / -1.99 dBTP. `config/content-assets.json` preserves the
original export and unmastered mono hashes and the exact FFmpeg loudness filter.
The original Ardour export is not modified. Authoring uses two-pass FFmpeg
`loudnorm` (-16 LUFS, -2 dBTP, LRA 11), resampling back to 44.1 kHz and trimming
only filter padding to retain the exact 162.136667-second duration. This is
loudness mastering/peak limiting, not a baked lo-fi or holotape filter.
The private MUSC follows vanilla `_PIPBOY_MUSIC_BLOCKER` (100 dB score ducking,
0.3-second fade and a silent track). Scene start/end, an active-scene watchdog
and player-load reconciliation manage only this owned music-stack entry; no
volume settings or shared vanilla music types are changed.

The recording follows the game's Radio volume slider. Scene radio actions
can reference a SNDR directly via HTID; no INFO/FUZ/voice actor is necessary for
this music tape. The holotape output model supplies the engine effect chain, so
no distortion is baked into the PCM. FUZ's normal header is 12 bytes followed by
LIP bytes and RIFF/xWMA audio; the older discarded voice prototype's XMA/container
assumptions were incorrect and are not used here.

## Original ESP asset dependencies

The canonical plugin requires `Fallout4.esm`, `Tactical Night Vision.esp`,
`ReduxRanger.esp` and `NVRH Enhanced.esp`, in that master order. Original ESPs and
archives are dependencies, never bundled or modified by packaging.

`tools/enable_asset_masters.py --redux /path/to/ReduxRanger.esp --enhanced
/path/to/NVRH\ Enhanced.esp` is an explicit, one-time authoring conversion.
It checks the audited source hashes in `config/asset-masters.json`, uses
fo4tools' typed FormID traversal, verifies all 390 encoded self references and
checks an inverse relocation against all 310 pre-conversion records. The plugin
filename and low 24-bit identities are unchanged; no recompaction occurs.
Original recipes receive a false `GetIsID == 2` condition (Boolean results can
only be 0 or 1). Enhanced's original helmet reference is initially disabled,
not deleted. Only the reference's world/cell child-group path is copied, not
broad WRLD/CELL payload overrides. Parent forms resolve through the masters.

The new fo4tools `esprefs` module is a bounded, non-interactive implementation,
not a dependency on xEdit's GUI. Its source and condition data adapt xEdit's
MPL-2.0 layouts; the pinned fo4tools checkout includes notices and license text.
Unsupported layouts fail before mutation. New inputs require a coverage audit;
never replace arbitrary 32-bit integers simply because they resemble FormIDs.

## Releases

Before publishing a release, ensure every pinned submodule commit is available
from its configured public URL; publish a changed build-tool dependency first.
Local dependency commits are not uploaded by Make.

Versions derive from Git tags, without a leading `v`. Do not tag a final release
until the installed package has passed its in-game playtest, including playback,
placement, decals and archive script loading without an older loose PEX override.

`.github/workflows/release.yml` builds numbered tags and supports a manual build.
Manual runs upload to Nexus only when `upload_to_nexus` is selected; that is a
real upload, not a dry run. Tag pushes upload/update the existing Nexus file and
primary download. The secret is `NEXUSMODS_API_KEY`; no push or upload is needed
for a local candidate. Source and public documentation remain in the repository,
not in the runtime download.

### Nexus changelog from tag text

Release workflows require an **annotated tag with nonempty release notes**.
The entire annotation becomes the Nexus changelog for that version; commit
messages, tagger details and cryptographic signatures are not included. Line
breaks are preserved. Write user-facing notes, not an internal development log.

After committing the release state, use `git tag -a 1.2.0` and write the notes in
the editor (or use `-F <notes-file>`). Do the same in the framework repository
for its `2.0.0` tag, with framework-specific notes. Creating local tags does not
upload anything; pushing them triggers their respective release workflows.

For a manual run from a branch, supply the `changelog` input when selecting
`upload_to_nexus`. A build-only run may leave it blank. A manual run on a tag
uses that tag's annotation, not a manual override. Missing release notes fail
before upload rather than silently publishing the underlying commit message.
The changelog is separate from the uploaded file's `description` field.
