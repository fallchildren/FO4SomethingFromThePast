# Blood on the visor — feasibility notes

Goal stated by the user: the game already puts blood on the player body. Find out
when those decals are attached, then attach a matching layer with random blood
(reusing Fallout 4 assets) that lasts as long as the body's own decals.

## Deliberate hit-window result — target identity is the next failure boundary

After the requested hit window, the diagnostic DLL's callbacks rise from 0 to
**185** at 01:53:27–01:53:42. Every callback passes session/wanted gates but lands
in `otherTarget`: `inactive=0 unwanted=0 otherTarget=185 playerEvents=0 accepted=0
noData=0 filtered=0 marks=0`. Sample last target form IDs are 0x1F970, 0x8252A,
0x29BAD and null, not player reference 0x14. Profiling remains off; NV was switched
off before the callback burst. Full log/metadata archived outside Git.

This supersedes the earlier lack-of-delivery hypothesis: the listener DOES receive
events in this window. All are rejected before `usesHitData` or damage fields are
examined, so loosening the physical-damage filter cannot fix this observation.
It does not prove which callback corresponds to actual damage received by the
player. The next check is event target/cause identity and runtime event layout /
registration semantics; do not simply substitute the aggressor or accept all NPC
hits. Vanilla Papyrus scripts also show explicit RegisterForHitEvent(playerRef)
registration, worth comparing without assuming that is required for this native
sink. No source or runtime changes made during this check.

## Earlier no-hit delivery and general first-person lag — initial diagnostics

User m05032 reports no blood after repeated hits and general first-person lag
independent of blood. Actual live DLL `8f62407b…`, shader `b6c6ceb3…`, preset
`3ac8fdb3…`, both atlases match. The log shows listener registration at startup,
but `playerEvents=0 accepted=0 marks=0` throughout the loaded session. Current
instrumentation only increments playerEvents after the session/wanted/target
gates, so this is not proof the damage filter is too strict, nor proof that no
callbacks arrived. No raw target/event pointers were read remotely.

The diagnostic candidate counts all callbacks, inactive/wanted rejections,
non-player targets, last target form ID and session/wanted state. It rechecks
idempotent listener registration after post-load/new-game, instead of assuming
GameDataReady registration survives. This is diagnostic/lifecycle hardening, NOT
a confirmed live delivery fix; the physical filter and artwork are unchanged.

For performance the existing profiler was disabled (`profiling:false`): no honest
steady-state CPU/GPU timings are available yet. The initial ~6.6 s shader compile
was asynchronous startup work, not an explanation for steady play lag. Rendering
one owner logs two material receivers by design, not proof of duplicate HUD draws.
Source review found a full-resolution material-scene copy outside previous copy
metrics, and shader metadata filesystem checks per visible draw. They are
candidates to measure, not established lag causes. The inspected session had NV
inactive, so do not simply blame the NV source/halo passes.

Added explicit global `profile:true` developer control: a bounded 30-second
capture, five-second reports, no shading changes, no stealing existing API capture
ownership, non-waiting GPU query polling. Material-scene CPU/GPU copy cost now
joins copy counters/timings. Epoch counters and rolling-256 timings are labelled
separately. Follow docs/material-diagnostics.md for three separate fixed-scene
captures (FP, TP, FP+NV); these measure overlay scopes, not whole-game FPS.
No capture has been run in the actual game yet. Candidate DLL
`b92e703cd203056037c80d79a4f8705f73a86f222bb2c9bd64c1a75ae55300b0`
builds successfully; both host suites pass (40 consumer tests, 2594 blood checks,
plus capture-control/parser tests). HLSL `b6c6ceb3…`, preset `3ac8fdb3…`, atlases
and artwork are unchanged. Diagnostic DLL installed on user request, with the
after-write hash matching the candidate and a backup retained. No profiling
control has been armed yet; callback delivery and performance measurements still
need live verification.

## Installed per-impact candidate — live delivery FAILED so far

User m04825 approved trying independent impact stamps. This replaces the episode
layout, not the approved world NV, helmet illumination, palette or rain algorithm.

- Native `TESHitEvent` listener filters the player target (form 0x14), owned event
  hit-data presence, positive finite health/physical damage, and prediction/victim
  veto flags. This is a **physical-hit approximation**, not proof that the native
  screen-splatter renderer emitted blood for each event. No unsafe global-list or
  scene-tree fallback remains in this candidate.
- The callback retains no actor/effect/event pointers and publishes only a scalar
  sequence/epoch through bounded atomic CAS. Save transitions deactivate/reset the
  epoch; a callback ticket from an older save cannot enter the new session.
- At most two marks, each with its own 30-second age and flow clock. New hits fill
  an empty slot or replace the oldest. Remaining marks do not reposition. Two
  live marks avoid the same corner. Frame bursts retain only the newest two hits.
- New 2x2 atlases (512x768, four native shapes, plus matching linear wet support)
  use the actual game atlas. Per-hit geometry chooses edge position, shape, size
  and horizontal mirror while keeping gravity down and the aiming area clear.
- Root preset opts into `blood.impactStamps`; legacy presets retain their prior
  layout. Per-mark alpha is half the .7 layer budget, so two fully overlapping
  marks remain below .5775 combined alpha. Source art is not sprayed full-screen.
- Rain advection is still shared, but stamped blood samples a local path field
  at LOD0: a small screen-space slice/implicit minification could otherwise erase
  every path. Water and ordinary full-visor blood keep their original gradients.

Validation: native build, 40 consumer tests, full host suite (including 2594 blood
model/filter/concurrency checks), and 118 real D3D GPU checks pass. Actual atlas
rendering gives 239 extra flow pixels, 191 above 2% added opacity, in a 512x288
single-stamp fixture; four rendered variants differ, preserve the centre, and
repeated rendering of one hit is identical. Tests cover two-mark premultiplied
alpha budget, 30s expiry, oldest replacement, burst limits, paused/inactive save
cancellation and narrow/wide viewport bounds. Existing material warnings remain;
these are synthetic tests, not in-game event-registration or stability proof.

Candidate hashes: DLL `8f62407b…`, HLSL `b6c6ceb3…`, definition `3ac8fdb3…`,
`visor-blood-stamps.dds` `a40618d1…`, `visor-blood-stamps-wet.dds` `e6bdf60f…`.
Installed all five on user request, with every after-write hash matching the
listed candidate. Backup retained. Old episode textures are unused, not deleted
automatically. Live hit registration/appearance remains unverified; no commits,
tags or pushes.

Live verification must first show `blood hits: player TESHitEvent listener
registered`, then increasing `playerEvents`/`accepted` and `marks` 1→2 on physical
hits. If real events fail the filter, inspect logged health/physical/noData fields
rather than silently restoring global scans. Third hits should replace one mark,
not move both. The original AMDGPU hang is still unattributed and NOT claimed
fixed; this candidate removes a known unsafe scanner but needs a controlled trial.

Preview files (neutral background, not game captures):
`third_party/native-overlays/build/shader-check/blood-impacts.ppm` (four independent
placements and a combined case) and `blood-taste.ppm` (one ageing mark).

## Installed episode candidate — superseded in source, unchanged in game

Continues from the current restrained art (no rollback): unchanged static DDS
`5fa85c69…`, palette, maxOpacity .7 and flowSpeed .45. Two targeted changes:

1. `blood.flowMask` references `visor-blood-wet.dds`, an offline soft downstream
   region derived from the existing splash alpha. A 33px dilation, overlapping
   downward offsets and 6px blur replace the six sparse runtime alpha taps and
   their per-pixel branch with one linear t1 sample. Flow without this optional
   mask stays inside the static splash alpha. This removes the restrictive fan
   that suppressed almost all runs; it is not a physical fluid simulation.
2. Opt-in `blood.varyPlacement` chooses bounded horizontal mirroring, cropping and
   scale when a wet episode begins. The same transform is applied to splash,
   support and flow UVs; vertical scale stays positive so gravity is not flipped.
   Layout is latched until the raw blood level reaches zero. This varies blood
   **between wet episodes**, not independent marks on every hit. No new hit hooks
   or player-specific attribution have been added; the coarse existing detector
   remains unchanged. Recreating the owned instance also chooses a new layout.

Validation: native build, 40 consumer tests, full framework host suite including
533 blood checks, and 115 actual D3D GPU checks pass. Same 512x288 preview now has
276 added moving pixels versus 7 before; **169 exceed 2% added opacity**, with
max added alpha .3404. Four tested layouts keep the aiming area clear. Tests also
prove no per-frame jitter, UV bounds, downward motion and zero-level clearing.
The authored wet mask regenerates byte-for-byte with
`python3 tools/make_visor_blood.py --flow-mask --check`.

Candidate artifacts: DLL `295fabd2…`, shader `d448808a…`, definition `f9cb176d…`,
new wet mask `7c5abc62…`. Install all four together on a fresh launch; existing
static art and original rain map need no replacement. Preview:
`third_party/native-overlays/build/shader-check/blood-taste.ppm` (illustrative
phases/levels, not game captures). Installed on user request with all four
after-write hashes verified; backups retained. Existing static art and rain map
were not replaced. No commit/tag/push; in-game stability and appearance pending.

**The GPU hang is NOT claimed fixed.** Simpler shader work is not proof of the
original hang's cause. The existing unsynchronized temp-effect scanner is also
still an unresolved release safety issue (below). This needs a controlled short
in-game trial, not an assertion that the synthetic tests establish stability.

## Art pass rejected in game — freeze investigation and missing flow

The installed art revision (shader `f84b8ff5…`, definition `e1109f58…`, DDS
`5fa85c69…`, unchanged DLL `97d177e6…`) is **not approved**. User reports almost
no moving drops, a freeze, and repetitive fixed splash positions.

Read-only investigation:

- NativeOverlays.log shows successful shader preparation at 17:20:13.999, then
  normal blood sampling through 17:22:42.299 with level reaching 1.000. Thus the
  missing runs are not explained by zero blood, a missing resource or failed
  shader compilation.
- Kernel journal at **17:23:04** records `amdgpu: ring gfx_0.0.0 timeout` and
  identifies `Process Fallout4.exe ... thread dxvk-submit`, followed by GPU ring
  resets/device recovery, recurring at 17:23:14 and 17:23:24. This confirms a GPU
  hang, not its responsible shader/mod. There is no matching fresh crash report;
  the available Addictol reports are from the preceding day's mesh failure.
- The game process had exited before inspection, so no live stack was captured.
  Reading the GPU devcoredump was denied by permissions; no privilege escalation
  or driver setting changes were attempted. Full evidence is kept outside Git.
- The authored GPU preview itself reported only **7 added flow pixels** at
  512x288 in its fresh sample. Accepting `added>0` was an inadequate artistic
  acceptance criterion. The sparse upstream alpha fan plus reduced coverage and
  speed suppresses the previously visible paths too aggressively. This explains
  the art regression, not the GPU hang.
- The two splash placements are baked into the texture; the implementation never
  varied them per impact. Restrained composition alone cannot solve repetition.

Do not ship this art pass. First isolate the GPU regression with the previous
known-working blood shader/preset/texture as a controlled rollback, preserving
logs and not attributing all hangs to our code without evidence. Then implement
stable per-impact variation (not per-frame random jitter) and coherent visible
runnels from those marks, instead of tightening this baked-mask approach further.
No runtime files were changed during this audit.

Separate code-review issue, **not established as the cause of this GPU hang**:
The installed episode build's BloodProbe.cpp reads globalTempEffects and calls effect virtual methods
on the render hook without synchronization; the new per-impact source removes it.
A size cap and SEH do not make
concurrent container/pointee access safe; the existing comment claiming updates
can only cause stale numbers is incorrect. Resolve ownership/thread-safety before
release, rather than repeating the earlier unsupported lock-free safety claim.

## Historical artistic integration attempt — installed, not approved

Reviewed the actual game `BloodSplatter_atlas_d.DDS` already used by the static
layer. Its useful visual language is irregular clustered drops, broken-up dry
gaps and dark red cores, not three equally prominent full-size splashes plus an
independent sheet of flowing blood. This asset review is **not** a capture of the
engine's final blend pass or a measurement of its on-screen coverage.

The candidate keeps the native tile pixels and the working rain advection, but:

- Replaces three large placements with a clipped 280px upper-left hit (alpha
  gain .85) and a faint 180px lower-right countermark (gain .45), at 1024x576.
  The central aiming area remains empty. Corrected the DDS writer's previously
  inverted rows: DDS is top-down, so authored placement now agrees with UVs.
- Static area above 10% alpha drops from 16.73% to 4.71%; mean texture alpha
  from .1285 to .0284. These are texture metrics, not final game screen coverage.
- Lowers preset maxOpacity .8→.7 and flowSpeed 1→.45. Flow colour
  [.30,.008,.01] is nearer the native atlas's dark red core (median
  [.298,0,0] where alpha>.3) than the previous [.34,.035,.03].
- Restricts additional runnels to a bounded upstream support fan sampled from
  the splash's alpha. No source wet marks means no extra flowing blood, even
  at a nonzero global level. This is a cheap artistic support mask, not a
  simulation or a guarantee of mass/temporal continuity. Mapped runs taper
  earlier than the static residue using smoothstep(.15,.65,level).

39 consumer tests, the framework host suite, and 110 real-D3D GPU checks pass.
The GPU tests load the actual candidate splash and rain map, prove extra flow
exists, keep the central aiming area clear, and clear both at zero engine level.
A moving-only centroid test measures 31.25→36.5 pixels over half a second, inside
its support region; static splash alpha is excluded from that measurement.

Neutral-background rendered sample frames are in
`third_party/native-overlays/build/shader-check/blood-taste.ppm` when running the
optional authored-asset study. They are illustrative phase/level samples, not
actual game captures: the runtime flow clock is not reset to zero on each hit.
Full-frame performance and combined native-plus-visor appearance still need an
in-game trial. No runtime readbacks, new hooks, NV changes or blood-attribution
changes in this pass. Deploy the shader, definition and DDS together on a fresh
launch; no new DLL is needed. Installed on user request, with after-write hashes verified for all three files:
shader `f84b8ff5…`, definition `e1109f58…`, blood DDS `5fa85c69…`.
The existing DLL and engine blood detection were left unchanged. In-game artistic
approval is still pending; nothing committed, tagged or pushed.

## Installed per-impact marks — visible, look not yet approved

Two defects were found live and are fixed.

**Impact source.** `TESHitEvent` never reported the player: every session logged
`playerEvents=0` while `otherTarget` climbed (137 callbacks, all other actors). Damage
is now read from authoritative engine state instead —
`PlayerCharacter::GetActorValue(ActorValue::GetSingleton()->health)` — and any decrease
above 0.5 HP stamps one impact through the same inbox, so placement, atlas tile,
lifetime and the two-mark cap are unchanged. `healthHits` is logged alongside the
event counters.

**Placement.** Marks were submitted but invisible: `BloodImpact::Apply` positioned
them as fractions of the layer quad, and the visor quad is a padded cover rect
(`before=(-1.181,-3.150,2.363,6.300)`, roughly three screen heights), so every mark
landed outside the visible aperture. Apply now places marks in screen space: outer
thirds only (the aiming centre stays clear, inner edge at least 0.32 NDC from the
middle), 16..22% of screen height, `2:3` atlas cells, per-mark mirror/rotation, and
never outside the visible area at any aspect ratio. `tests/test_blood_probe.cpp`
asserts this for all aspect ratios across 256 seeds (2594 checks).

Verified live: `marks=2 sequence=13 healthHits=13 level=.891`, and the user confirms
the marks are now visible. Their appearance is **not** artistically approved — the
user deferred polish ("they just look a bit strange") in favour of other work.

## Installed functional baseline — before the art pass

The engine-driven blood layer is working in game. The earlier black/grey runnel
attempts were not an artistic tuning problem:

- A layer-level `tint` was accepted as an unknown key but never parsed or sent to
  the shader. White fill therefore stayed grey. Runnel colour is now explicitly
  parsed as `blood.color` (encoded RGB, three finite numbers in 0..1).
- `wet.x > .5` was not an exclusive blood flag: that slot also carries the rain
  clock and normal-lit material gain. Negative `wet.w` now selects only blood,
  preventing runnels on other artwork and structural material layers.
- The generated map's channels were incompatible with the rain codec. The
  candidate reuses **the existing `glass-fx/rivulets.dds`**, unchanged, and the
  shared `AdvectRainRivulets` helper derived from the vendored Toadstorm shader.
  RG are normals; BA are flow controls, not density or phase. Both water and
  blood now use the same dual-rest/triangle-blend advection; blood runs at one
  quarter of water speed. Coverage is inferred from the advected RG shape, with
  neutral-normal quantisation noise excluded. This is not a fluid simulation or
  a reconstruction of physical blood thickness.
- Added runnels are straight-alpha-composited with the original splash using the
  explicit blood colour, then transfer-converted and premultiplied once by the
  normal artwork path. Static splash colours remain authored; world NV, rain
  colour and approved helmet illumination are not retuned.

Validation: native build, both host suites, real D3DCompile/ABI checks and 106 GPU
checks passed. New GPU cases verify red on empty artwork in linear and encoded
output, zero level/dry map/no-flow inactivity, no effect on non-blood layers, and
actual downward advection. The real shipped rain map produced 613 covered and
686 temporally changed pixels in a 64x64 fixture. This is signal validation, not
in-game artistic approval.

This functional baseline was installed and user-approved: DLL `97d177e6…`,
shader `03235f47…`, definition `57302862…`. The rain DDS was reused unchanged.
The rejected generator/map were archived outside Git and removed from the
candidate payload. An earlier installation's generated `blood-flow.dds` is now
unused by the active definition; it has not been deleted from the game here.

## Historical feasibility investigation

The following header-based investigation predates the working runtime detector;
its proposed storage/attribution routes are hypotheses, not current guarantees.

## What the engine actually does (read from the vendored headers)

`third_party/native-overlays/native/extern/commonlibf4/include/RE/`:

- `RE/S/ScreenSplatter.h` exposes only `ScreenSplatter::Clear()` (ID 2194783) and
  `ScreenSplatter::Update()` (ID 2194781), plus
  `ScreenSplatter::SCREENSPLATTER_TEXTURES { kColor, kAlpha, kFlare }` and
  `RE/S/ScreenSplatterType.h` `{ kBlood, kBlood2, kBlood3 }`. **This is the
  camera/viewport splatter** (what smears the screen when the player is hit),
  not the decal on the body mesh.
- `RE/B/BSTempEffectScreenSpaceDecal.h` — `permanent` flag plus a deferred decal
  handle. `TYPE { TEMP_EFFECT_TYPE::kDecal }`.
- `RE/B/BSTempEffectGeometryDecal.h` — the skinned body decal: `projection`,
  `origin`, `vector`, `scale`, `bodyParts` (bitmask), `subTex`, `fading`,
  `decalGeometry`/`parent`. `TYPE { kGeometryDecal }`.
- `RE/B/BSTempEffectWeaponBlood.h` — `weapon` + `fBloodAmount`, with
  `ClearEffectForWeapon(NiAVObject*)`. This is blood *on the weapon*, not skin.
- `RE/B/BGSDecalGroup.h` — `permanentGroup`, `manualSaveLoad`, `decalGroup`,
  `pendingDecals`. `RE/B/BGSDecalEmitter.h`, `RE/B/BGSDecalNode.h` exist.
- Blood source data: `RE/T/TES.h` `bloodDecalPreload1`, `RE/T/TESRace.h`
  `bloodImpactMaterial`/`dismemberBlood`, `RE/B/BGSBodyPart.h`
  `dismemberBlood`/`bloodImpactMaterial`/`onCrippleBloodImpactMaterial`.
- `RE/B/BSShaderManager.h` has a `kBloodSpatter` shader type (0x9).

Conclusion: body blood is **decal geometry owned by the renderer**, promoted
through `BGSDecalGroup` (`permanentGroup`, `manualSaveLoad`) with per-decal
lifetime handled by the engine, while the screen smear is `ScreenSplatter`.

## What this means for a 2D overlay

The overlay is screen-space artwork. It cannot add real decals to the helmet
mesh, and copying the engine's decal placement is not possible from the
available bindings. So the achievable, honest feature is:

1. **Detect** that the body currently carries blood (and how strong it is).
2. **Drive an authored overlay layer** — random blood texture from Fallout 4
   decal assets (`bloodDecalPreload*` / `DismemberBlood` art) — masked to the
   visor aperture, composited before the HUD like the existing artwork.
3. **Match lifetime** to the body decals by tying the layer's fade to the
   detected state rather than a fixed timer.

## Detection options, cheapest first

| Option | Signal | Risk |
| --- | --- | --- |
| Hook `ScreenSplatter::Update` | camera smear activity | only fires for screen splatter, not body decals; fires very often |
| Scan `BSTempEffect` list for `kGeometryDecal` | real body decals, `bodyParts`, `fading` | requires a temp-effect list binding; lifetime is engine-owned |
| Read actor blood amount via `BGSDecalGroup`/body part data | persistent state, save-compatible | layout not verified at runtime yet |
| Papyrus `ApplyBloodyMessSpell` / magic effect | coarse, event-driven | only fires for specific kills |

`RE/B/BGSEntryPoint.h` shows `kApplyBloodyMessSpell` (0x88) - proof the game
routes body blood through a spell/effect entry point, which may be the cleanest
detection edge.

## Constraints

- Decal lifetime is engine policy (`permanentGroup`, `manualSaveLoad`,
  `fading`). We should mirror observed state, not invent a timer.
- Assets must be redistributable: only reuse Fallout 4 content as a **loose
  reference in a user's install**, not repackage Bethesda art into our archive
  without permission. The existing licence gates already enforce this for other
  assets.
- Screen-space blood must respect the existing aperture mask, HUD ordering and
  NV tone so it does not tint or brighten the world.
- No save-baked state: the layer must recover after load, like the visor.

## Suggested first experiment

Cheapest decisive test, no decal knowledge required: hook the temp-effect list
once per second, count `kGeometryDecal` entries whose `bodyParts` includes the
player's parts, and log count/`fading` for a few minutes of combat. That proves
(a) whether body blood is observable at all from the plugin, and (b) how long
the engine keeps it. Only then author the overlay layer and its fade.

## Decision on the screen-space optical halo

Final experiment (2026-12-04): optical strength raised to 16x via the explicit
`nvHalationBoost` control. Live log confirmed `outcome=submitted source=ready
valid=true diagnosticGain=16` on the installed DLL. User reported that the NV
image became blurred while **the overlay did not change at all**.

Interpretation: the additive halo is submitted and reaches the framebuffer, but
at 16x it only produces a broad unfocused veil instead of localised rim glow.
The halo pass therefore multiplies the full-frame source before the receiver mask
is applied, so its contribution is dominated by the lens area, not by highlights
that sit next to the inner rim. Fixing that requires restructuring the pass
(threshold the scene, mask to the rim neighbourhood, composite separately); a
strength or radius change cannot.

**Decision: this route is closed** as the user requested after the single
diagnostic. The optical halo (`nightVisionHalation`, `nvHalationBoost`, halo
field/pass/cache entry) should be removed from the working tree rather than
shipped half-working. The approved features are unaffected: material NV
illumination, reference tone, shader cache, native camera gate/fade.

Status: research notes only. No code changed, nothing installed; the boost was
returned to `false` in the live control.
