# NV interior glow — findings and isolation plan

## Current installed trial — native camera-return fade

The user supplied `2026-12-04-120018_hyprshot.png` and reported that returning
from third to first person still did not fade correctly. The matching installed
build is the a27/d8 trial below; the live log shows camera state changes and
successful reference-NV submission. The screenshot still does not establish a
useful optical rim halo. Do not mark the optical goal visually approved.

The remaining return path still depended on Papyrus opacity: its `wanted`
condition included first person, so a native camera gate could allow drawing
while requested opacity remained zero until the VM event ran. This candidate:

- Keeps the helmet instance requested/ready while worn in either camera.
  Papyrus owns equipment, colour, menu policy and lifecycle, not camera state.
  Startup unregisters saved camera callbacks; a compatibility event remains a
  no-op. No camera-triggered equipment scans or opacity requests.
- Adds `CameraVisibilityTransition`, separate from requested instance opacity.
  Leaving an allowed camera hides immediately. Re-entry eases from zero over
  200 ms of native frame time, observing transitions at the draw boundary as
  well as ticking. Fade time does not advance until resources are active.
  Explicit both-camera definitions remain unrestricted without the added fade.
- Applies this multiplier to artwork and optical halo, not NV grading, source
  extraction or adaptation timing. The approved NV tone is unchanged.
- Adds explicit owner-scoped `nvHalationBoost` (default false): a temporary 16x
  optical-only diagnostic, independent of material views. It leaves world NV,
  material illumination and alpha unchanged, and logs `diagnosticGain`. This is
  for a controlled visibility comparison, not a production-strength retune.

Validation: native build, Papyrus compile, both host suites, diff checks and
97 synthetic GPU checks pass. Camera tests cover immediate hide, a 200 ms fade,
rapid re-entry, repeated observations, resource-wait time and unrestricted policy.
GPU checks confirm the optical contribution follows camera alpha and the explicit
boost without changing background channels/alpha. No live fade/glow approval yet.

Ready artifacts:
- DLL `80f2c4b718a542d6eb8747bcb6dfa0286a322c1aea88d6b6d1f549d572a2f226`
- quest PEX `954a1ac5de6d4754f4d1b366b512d616a8ddaeaf14d0c41a9c258bd0de680768`
- shader unchanged `d8c023f644f3f84ee3765fed549c5c561075ceedc6d9a7e0e49d5d7830680e2f`

Now installed and hash-verified after the user closed the game. Replaced only
DLL and quest PEX; backed up both, verified 29 protected paths unchanged and 16
resource dependencies. Shader, definition, controls, settings, textures and
archives were unchanged; the halo diagnostic boost remains off. Existing shader
cache records remain eligible if source/compiler/flags are unchanged. Keep the
matching new DLL and PEX together. Rapid live first-/third-person fade verification
is pending.
Before public release, bump/enforce the framework dependency: this PEX must not
be paired with the published 2.0.0 renderer lacking native camera control.
No commits, tags, pushes or publication. Halo visual approval remains open.

## Previous installed trial — render-time camera gate and colour-safe optical cutoff

The installed optical-v2 trial did not pass the live test. The user reported no
real glow and up to one second of visor persistence on leaving first person.
Screenshot `2026-12-04-111419_hyprshot.png` shows a red NV preset. The actual live
log confirms optical `outcome=submitted`, source ready/valid 512x256, and evaluated
tint (.8782,.2494,.2494), grading (2.4816,1.3284,0). Thus this was not merely a
stale shader, missing source or disabled optical pass; submission still does not
establish sufficient visible energy.

Two concrete weaknesses are corrected in the current trial build:

1. `Renderer.cpp` previously used Papyrus visibility/opacity without enforcing
   `definition.when` at draw time. Slow VM event dispatch plus the authored fade
   could retain first-person artwork after switching. New `GetEngineCameraState`
   reads the engine state at the render boundary; `CameraPolicyAllows` enforces
   first-only=0, third-only=8, both=true unrestricted, neither=false hidden,
   unknown/transition hidden for camera-specific artwork. It gates drawable
   detection, material scene requests, NV consumer/profile selection, field
   production and per-owner drawing. It does not change requested visibility,
   unload resources or replace Papyrus equipment/menu policy. Bounded camera-state
   logs are included. Actual switching latency still needs live confirmation.
2. The optical threshold used Rec.709 luminance, strongly discounting red/blue
   phosphors. It now uses peak-channel signal while preserving RGB hue. A .35
   pure channel with threshold .2 produces .15 for each of red/green/blue, rather
   than rejecting red/blue. This is a stylized cutoff, not photopic calibration.
   No approved NV grading, adaptation timing, material strength or halo strength
   was changed. The new optical result still requires visual approval.

Validation: native build, both host suites, diff checks and 95 GPU checks pass.
The GPU additions verify red/green/blue threshold response and hue preservation;
pure camera-policy tests cover first/third/transition/unknown/both/disabled cases.
The new DLL/shader are now installed and hash-verified after the user closed the
game. Preset, quest PEX, controls, settings, textures and archives were unchanged.
Both replaced files were backed up, 29 protected paths remained unchanged and
16 dependencies (including the existing quest PEX) were verified. Installed hashes:
- DLL `a27c7a811f41b7e5543faad51ae193ba0d7ad0d7ed79d9aabc083a66eb2f20ed`
- shader `d8c023f644f3f84ee3765fed549c5c561075ceedc6d9a7e0e49d5d7830680e2f`

Launch again to load the native camera gate. Check rapid first-/third-person
switches and red/green NV rim glow; do not call either live symptom fixed until
retested. No commits, tags, push or publication.

## Previously installed trial — rim glow, supported tone preset, camera switching

The user confirmed TTS works again after restoring its deleted shaders. That
failure was not established as caused by this mod; do not describe TTS as still
broken. User priorities are optical rim glow, shipping the approved NV appearance
without developer controls, and intermittent first-/third-person visibility.
Commit/release preparation waits for these trials, especially glow + preset.

New trial build is installed and hash-verified; live glow/preset/switching approval
is still pending:

- Supported root `nightVisionTone: "reference"` in the shipped definition selects
  the exact approved tone. Default `legacy` preserves other consumers. Explicit
  owner-scoped developer `nvReferenceTone` overrides remain available; omission
  leaves the definition authoritative. Fresh installs need no debug JSON.
- Optical bloom now has its own 512x256 RGBA16F single-mip field (1 MiB, budgeted).
  Source samples use the selected displayed NV profile without irradiance
  compression, and are bright-extracted before averaging. Structural coverage
  masks the optical source; composite filtering does not threshold it a second
  time. Material illumination still uses the original independent regional field.
- Bounded `NV optical halo` logs distinguish submission, source unavailability,
  NV inactivity, diagnostics disabled and unsupported pipeline. These logs are
  not numeric GPU energy readback or visual approval.
- Camera/menu/equipment refresh requests get a one-shot 150 ms settling recheck;
  a refresh that arrives while busy is no longer silently discarded at the end
  of the current refresh. The existing slow safety poll remains. This addresses
  concrete timing weaknesses, not every possible missed event; rapid live
  camera/menu/equip testing is still needed. Updated Papyrus bytecode is built.

Validation: native build, both host test suites (37 NCR tests, 48 NV schema/logic
checks, cache/worker tests), and 82 synthetic GPU checks pass. The new GPU fixture
runs actual optical extraction, structural masking and composite, including a
small highlight erased by the old average-before-threshold design. It checks
uncompressed energy, opacity/aperture masking, NV off, threshold, rim spill,
alpha preservation and optical allocation/reset. No in-game FPS/visual claim.
The delegated camera reviewer failed before work with the harness module error;
main performed the investigation locally, no missing delegate result assumed.
The real production-compiler smoke test also passed for all five entries and a
separate warm process achieved 5 hits, no compilation, ~47.8 ms worker I/O. The
cold smoke run under Wine was unusually slow (~1024.7 s for PSMain); do not use
this as an in-game timing prediction or promise a fast first-ever load. Shader
preparation remains asynchronous. Monitor actual in-game cold-cache timings;
the new source necessarily invalidates previous records.

Installed artifacts for the current local trial:
- DLL `cc8bae8514971449f90bde7eecb4632cf0194d30e9be5b8b5e72646ac8513e13`
- shader `25eb073684a539a9e80fb6bef1fd3e5d2ffd7d5a70750cc43cef05524228c1f5`
- definition `f4dbe607c8ac1f95cef770837b7f1d351c66e771d6b9d3aa2d379807783b1e1d`
- PEX `3c9bd18827ca4228c1228a623405d8a182e36355768ceb8b8fecd33586dd81ab`

Deployment completed with the game confirmed closed. Replaced only matching
DLL/shader/definition/quest PEX and the diagnostic control. The latter preserves
other values but removes explicit `nvReferenceTone`, so this trial proves the
supported preset. Normal artwork and approved illumination remain enabled.
Backed up all five files, verified their installed hashes, 26 protected paths
unchanged and 15 resource dependencies; no archive modification. Private deploy
helper and reports are outside Git in a durable user-cache directory because
older temporary helpers had disappeared. No commits, tags, push or publication.
Release-phase dependency/version requirements still need updating so the consumer
does not accept an older framework lacking these extensions. Check actual cold
compile timing, halo submission logs and rapid live camera/menu/equip transitions
before declaring this trial successful.

## Approved baseline — installed before the new trial above

This section supersedes older milestone/status paragraphs below, which describe
successive experiments rather than the current installation.

The user requested completing the first-/third-person NV match and deploying a
new build. Reversed the NV-only glass-tint trial in source as described below.
For the remaining brightness mismatch, manually warped the same static painting
into 200x160 patches and sampled only its upper landscape (excluding NPCs/frame).
Median RGB: first (.37255,.54510,.32549), third (.26275,.42745,.22353). Perspective,
JPEG compression and non-identical camera/exposure remain limitations; this is
not a pixel-aligned engine calibration or a proven runtime root cause.

Added a static reference-profile-only correction after evaluated tint:
`encodedRGB *= pow(max(saturate(displayLuma),1e-6), .35*activation)`.
It preserves display hue ratios and exact black while lowering lifted middle
values. Legacy grading, illumination input, material strength and eye-adaptation
timing are unchanged. Shadow tests now count recovered nonzero samples instead
of incorrectly requiring brighter aggregate energy when the requested correction
is to lower that energy. Both repositories' tests and 70 GPU checks pass;
independent transfer/hue checks pass. GPU synthetic shadow aggregate is .351062
versus legacy .462221, while more shadow samples remain nonzero; this is not
proof of the live screenshot match.

New shader SHA-256:
`d720a5434dc16dbb7a8896581d8ea9419860237a3a5d170fc73b20a13e3b4ba2`.
Deployment now completed after the user closed the game. The guarded installer
verified that the reference control was active for `fcNCR.HelmetVisor` and normal
artwork was enabled. Replaced only shader, rollback DLL and definition; all three
SHA-256 hashes were verified after transfer. Backups created, 31 protected paths
unchanged, 15 dependencies verified, no archive modification. No control/settings
or cache files were replaced. The previous running-game refusal made no changes;
this later authorized deployment succeeded. No commits, tags, push or Nexus
publication. The user approved the in-game calibration and requested leaving it
at this setting. Freeze the installed reference balance (`d720a543...`), restored
authored glass tint and approved helmet illumination; do not make further NV
tone/brightness/adaptation adjustments without a new request.

The approved interior illumination works (strength 1.1, artistic irradiance scale
24). Shader caching is implemented and has shown five warm hits in game. The NV
reference tone and shadow toe are installed. Rim halation still has no useful
visual result; its separate bright-pass revision remains open. TTS is reported
completely broken, not just its NV, and the cause remains unestablished.

Reviewed all three latest gaming-box screenshots, not just the newest two:
`20261204014911_1.jpg` is third person; `20261204014914_1.jpg` and
`20261204014916_1.jpg` show the first-person rim. The remaining first-person image
looks brighter/more washed out through shadows and midtones. The comparison is
not a pixel-aligned A/B, but it does not support declaring lens tint the cause.
The user rejected disabling tint during NV and requested reversing that trial.

Removed `nightVisionTintStrength` from schema, parser, renderer, definition,
documentation and its trial-only tests. Authored lens tint is again .34 without
an NV-specific override; definition SHA-256 is
`bf36457bd260f0dbf2d759cb676a9ac85690afb90cd544b8d40379787a0bd902`.
Rebuilt rollback DLL SHA-256:
`57c3100f637d25c6c76ef0149ef47f21f4a1f023d2df998e1b13afb06ad6e8fd`.
Both repositories' tests and the native build pass. The standalone tint rollback
did not modify the approved shadow-toe shader
`6007e9ffbdb60ca22ad052eae363ec71a3cd712108547073be31b5f14ac41dde`.
The newer bundled calibration above intentionally supersedes that reference-tone
output and is now installed; this hash identifies the earlier shadow-toe baseline.

**Installation completed:** the first rollback attempt refused while the game was
running and changed nothing. The later authorized three-file deployment succeeded:
DLL `57c3100f...`, definition `bf36457b...`, shader `d720a543...`. The rejected tint
trial (`1767718e...` / `68a84bd3...`) is no longer installed. Settings/control,
textures, PEX, meshes, archives, cache and unrelated work were preserved.
No commits, tags or pushes for this rollback.

## Historical original requirement

Keep the working world night vision unchanged. Add optional, soft NV-driven
illumination to the helmet's structural interior only. Do not grade the artwork,
illuminate dirt/condensation automatically, or substitute screen bloom for lighting.
The installed first prototype did not meet this goal: the user saw degraded NV
and no visible interior illumination. **The live regression is not yet isolated.**

## Implementation under investigation

- `third_party/native-overlays/native/src/Renderer.cpp`:
  `DrawNightVisionPass`, `PrepareNightVisionGlow`, per-receiver b3/t5 bindings.
- `third_party/native-overlays/native/src/shaders/layer.hlsl`:
  `NVGlowPS`, `NVGlowMaskPS`, `AccumulateNightVisionGlow`.
- `third_party/native-overlays/native/src/NightVisionGlowField.{h,cpp}`:
  owner-local 128x64 RGBA16F mip chain, 87,384 bytes.
- `Data/NativeOverlays/ncr-visor/motion-lab.json`: only structural layers 4/5
  (`interior-albedo.dds` and `brow-albedo.dds`) opt in. Strength 1.1, radius .5,
  specular fraction .02. Two default centres at (.35,.5) and (.65,.5).

Flow: clean scene -> NV world draw -> aperture-masked emission -> remove that
owner's opaque structural coverage -> GPU reduction -> optional material lighting.
No production CPU image readback. Shader compilation remains on the background
worker. A persistent bytecode cache is separately documented, **not implemented**.

## Verified observations

- The installed log confirms an NV world submission and field allocation. It does
  not prove field energy, successful per-receiver binding or visible lighting.
- The receivers occupy upper/lower border strips, not the aperture centre. The
  current Gaussian falloff strongly attenuates their contribution.
- An approximate 512x288 CPU resampling using the shader's positive-Z normal
  reconstruction gives mean n-dot-light about .42-.43 on the lower interior and
  .59-.60 on the brow, with mean falloff about .104 and .076 respectively.
  These are diagnostic approximations, not measured in-game constants.
- The NV grading functions/world-pass source were not intentionally changed.
  Identical source is not proof of identical compiled/runtime output.
- Recorded installed `rain-test` DDS hashes match the replacement package paths:
  droplets `a77167651f67e8f0c9ba4536cd530c95d931103298974ebaa446be4b5755f4f3`;
  rivulets `ea8ead986a25a3033a53fe14d7638e9fd46b2d4b0ed8ca0b24676ba2d62dd520`.
  A changed rain texture payload is therefore not supported as an explanation.

## Corrections to the first report

1. **The .122 incidence estimate was not valid.** The CPU probe decoded RGB as
   XYZ, whereas production reconstructs positive Z from normal-map XY. There is
   no demonstrated 88% incidence loss. Lambert n-dot-light is appropriate for a
   point source; choosing a point-like source may still be a poor artistic model.
2. **The authored GPU probe was incomplete.** It supplied structural masks but
   called `source(false)`, bypassing their draw branch. Its .431/.126 green values
   are from a synthetic bright-left/dark-right scene, not a live game readback and
   not the complete production extraction sequence.
3. **Prediction did not establish correctness.** .0009 versus .00023 is almost
   a fourfold difference. Stored sRGB albedo .211 decodes to about .0366 linear;
   using .211 directly overestimates reflectance. The measured mean .00023 and
   peak .0012 came from a low-resolution, direct-only diagnostic rendering, not
   the final composite. Peak .0012 linear is about 4/255 sRGB over black; the
   displayed difference depends on existing illumination, alpha and tone mapping.
4. **Two emitters are not fundamentally incapable of broad coverage.** Extent,
   depth, falloff and material response determine coverage. A broad/area proxy
   may look better, but this has not been demonstrated by the first experiment.
5. **State leakage was a hypothesis, not a root cause.** The old prepass did not
   immediately restore blend/t0, but each artwork draw rebound them. The outer
   compositor also restores engine state. We need an isolation test rather than
   claiming that an omitted immediate rebind necessarily changed the NV image.
6. During the earlier investigation `git checkout -- tests/check_shader_d3d.cpp`
   unintentionally removed uncommitted NV-test wiring. The fixture still existed,
   but `make check-nv-glow` no longer had a matching argument/entry-point handler.
   Earlier successful runs were historical evidence, not a reproducible current
   test target. Do not use blanket checkout to undo temporary probes.

## Confirmed root cause: the aperture masked away its own light

Numeric reproduction of the live sequence (known full-quad energy, no NV sampling):

| Structural masking | Left | Right |
| --- | --- | --- |
| enabled (shipped behaviour) | .0027657 | .0013323 |
| disabled (temporary probe) | **1.0** | **1.0** |

With real NV energy the same comparison was invisible below the noise floor, but
the known-energy test is unambiguous: the light survived extraction and was then
destroyed by the masking pass.

Cause: the masking loop in `Renderer.cpp` (`PrepareNightVisionGlow`) selected
occluders with `if(!layer.normalMap || layer.definition.blend!=Blend::Normal ||
!Drawable(layer))continue;`. The runtime `layer.normalMap` holds
`NormalSource(l)`, which for a rain-enabled aperture is
`l.glass.dropletsMap`. The glass layer therefore qualified as an opaque
structural occluder and was drawn with `NVGlowMaskPS` at full aperture alpha,
multiplying the field by `1 - coverage` and leaving only the thin fringe.

All earlier symptomatic observations follow from this: "no illumination", black
isolated view, height-shadow bypass making no difference, and a raw field whose
weighted alpha (about .08-.14%) equals edge coverage rather than an image
intensity. The very low numeric alpha was masked coverage, not NV brightness.

Fix: `OccludesNightVisionSource` in `Overlay.h` requires
`!layer.glass.enabled && !layer.normalMap.empty() && layer.blend==Blend::Normal`,
and the loop uses it. Regression tests cover a rain-enabled aperture (excluded),
glass that also declares normals (excluded), an ordinary structural material
(masks), additive artwork (cannot subtract), and unmapped artwork. GPU tests
reproduce the legacy predicate erasing the field and the corrected predicate
preserving it while still masking structural coverage.

Also fixed in this build: `note` is now stored in the parsed control. It was
validated but discarded, so changing only `note` produced no new revision and no
fresh numeric request.

## Remaining magnitude problem, and the irradiance normalization

After the masking fix, live numeric sampling showed the field was healthy:

| Region | R | G | B | A |
| --- | --- | --- | --- | --- |
| Left | .116211 | .213867 | .090942 | **.873047** |
| Right | .053894 | .103210 | .038330 | **.874023** |

Aperture coverage is now ~87%, i.e. structural masking no longer erases the lens,
and the user still reported no visible difference. The cause is scale, not wiring:

display-referred NV radiance (~.2) x linear albedo (.211 stored sRGB decodes to
~.0366) x falloff (~.1) x n-dot-l (~.4) x strength 1.1 leaves ~3e-4 linear, far
below visibility. Treating display-referred image energy as radiometric
irradiance was the modelling error.

Fix: `kNightVisionGlowIrradiance = 24.0` in `layer.hlsl`, applied where the field
becomes illumination (`radiance = power * (kNightVisionGlowIrradiance *
glowControl.y * glowFrame.w * falloff)`). `glowControl.y`/definition `strength`
remains the artistic 0..4 multiplier. This is one explicit, asset-calibrated
illumination scale, not a physical measurement or a radiometric calibration.

The authored GPU study now calibrates its synthetic scene so the field matches the
measured live energy (left green .214, right .103) and asserts real visibility:

| Measurement | Value |
| --- | --- |
| Calibrated field green | .233 / .138, alpha .945 |
| Mean added light (structural mask) | **.0156** linear |
| Peak added light | **.0738** linear |

Converting those linear magnitudes over black gives roughly 33/255 and 74/255
sRGB. This is not a measurement of the final composite's mean/peak pixel change;
background light, alpha and subsequent processing matter. It is not necessarily
below the separate dark-readability fill. 53 GPU checks pass.
The shader was installed (SHA-256
`bcd8b30d334cc7c2d993d751afd510aba8c9f0c9442dea24340586acaf18fdee`) and hot-reloaded
without a restart. The user subsequently confirmed that the illumination works
and that the current strength is acceptable (1.1 on both structural receivers).

Remaining known weaknesses of the model, to revisit after a visual verdict: the
two-region point-like falloff still under-serves the wide interior; there is no
temporal smoothing; and the constant is calibrated against this asset set and
eye-adapted NV brightness rather than a physical measurement.

## Current visual target: first-person tone and optical glow

The user supplied nearby third-/first-person screenshots and requested a closer
first-person match plus soft glow. The third-person reference has a gentler,
more grey-green appearance and more readable shadows. First person is more
strongly green, high contrast and crushed in the shadows, with hard bright edges.
The camera positions/FOV differ, so these are not pixel-aligned comparisons.

A rough central-world ROI measurement, excluding orange UI and extreme values,
gave median display R/G and B/G ratios .603/.493 in third person versus
.380/.268 in first person. These are unregistered image statistics, not an engine
colour-space measurement or proof of a specific tint bug. The replacement grades
and tints a display-encoded proxy; its order relative to the engine's remaining
tone mapping needs checking before claiming fidelity to the third-person path.

Preserve the now-approved interior illumination strength. Do not confuse a world
NV tone match with stronger interior light or eye-adaptation timing. Proposed
separate work: (1) a bounded first-person tone response closer to the reference,
(2) independently adjustable optical halation from bright NV image regions,
keeping scene detail, artwork/scratches and HUD sharp. A thin optional spill over
the inner rim is distinct from blurring the whole frame or adding uniform fog.
The user confirmed that the optical glow should bleed onto the inner rim, and
subsequently authorized the previously deferred shader cache. The build below
implements those two items. **Matching first-person world tone to the third-person
reference remains open**; no NV grading/eye-adaptation change is included here.

### Halation/cache build installed for visual trial

- Opt-in `nightVisionHalation` on the glass: strength .25, radius .018 of viewport
  height, threshold .2, knee .06. A nine-tap bright-energy filter adds RGB after
  structural artwork, before HUD, so it can cross the inner rim without changing
  background detail/alpha. Approved material illumination stays at 1.1 and the
  explicit 24x illumination scale is unchanged. Diagnostics and NV-off/source-only
  suppress the optical composite. `nvHalation: false` is a separate owner-scoped
  hot A/B switch that leaves material illumination enabled.
- The 128x64 source is coarse; very small highlights can fall below threshold.
  This is a prototype, not a certified lens model or measured frame-time budget.
- Persistent worker-only DXBC cache uses five bounded slots under
  `Data/ShaderCache/NativeOverlays`. Full source, entry/profile, flags, compiler
  file identity and compilation policy enter the SHA-256 key; records validate
  integrity, structure, shader stage and applicable ABI. External includes remain
  unsupported rather than being cached without dependency tracking.
- Real-compiler tests in separate Windows/Wine processes passed: cold 5 misses;
  warm 5 hits with zero shader compilation; one corrupt slot caused 4 hits and
  1 compile; source edit invalidated all entries; invalid source could not use old
  bytecode; an unwritable cache still returned all five compiled shaders. These
  harness timings are not in-game performance measurements. Cache files are
  ignored by both repositories and absent from explicit package allowlists.
- Final native build, framework/root suites and 58 synthetic GPU checks passed.
  The halo fixture needed a fresh 32x16 target: the optional authored study had
  changed the shared target to 512x288, invalidating the old pixel index. With
  independent geometry/target, off-source rim green is .02439 and distant pixels
  plus alpha remain unchanged. Tiny-highlight sensitivity is still a real limit.
- Ready DLL SHA-256:
  `5837c3aaeb16c5d56ed0450e556f6594812a5e8ee89accfcc0057528476d858e`.
  Shader:
  `1c4dcd2f33dc8d4784531e8d3cc5f1026512247f4cff20d1cfa066aa59cec716`.
  Definition:
  `bf36457bd260f0dbf2d759cb676a9ac85690afb90cd544b8d40379787a0bd902`.
  Matching DLL/shader/JSON are now installed and hash-verified with the game
  confirmed closed. All three old files were backed up, 31 protected paths stayed
  unchanged, 15 dependencies were verified and no archive was modified. Diagnostic
  control and existing cache files were left untouched. Preflight compared shader
  function bodies with the installed approved version: NV display grading, NV
  transfer and material-glow accumulation are identical. Scene comparison confirmed
  that only the halation object was added; material strength stays 1.1.
  Live follow-up after the user reported no visible optical halo confirmed matching
  installed artifacts and a successful warm cache: 5 hits, 0 misses/rejections/write
  failures, zero VS/PS/halo compile times, worker I/O 6.670 ms. This is measured in
  the game, unlike the earlier separate-process harness test.

  The installed log has no per-pass optical-halo submission/energy audit, so cached
  NVHaloPS preparation is not proof of a draw or visible energy. No related shader
  creation/render failure was logged. Source/config/control checks exclude a stale
  definition or disabled opt-in, but the live visual cause remains unconfirmed.

  A concrete design weakness was identified: NVHaloPS reuses the 128x64 irradiance
  proxy, whose scene samples were averaged and intensity-compressed before bright
  extraction. It then samples/thresholds that coarse image while filtering. Small
  highlights may be averaged below threshold, and the sparse kernel has little
  source detail left to spread. Synthetic large-highlight tests do not establish
  usefulness on real lamps. This is a plausible explanation, not a measured live
  root cause. The next revision should separate optical bright-pass energy from
  material illumination, threshold before downsampling, and add bounded submission
  diagnostics rather than simply multiplying strength. No implementation or live
  change for that revision has been made during this log audit.

## First-/third-person NV tone trial (installed, visual comparison pending)

The user requested returning to the first-/third-person world-image difference.
Added opt-in `nvReferenceTone` to the hot control (default false). It is independent
of material diagnostic `enabled`, scoped to a matching visible/ready glass owner,
and selects only a local copy of the world-pass NV constants. The reserved fourth
grading component carries the selector; the 64-byte NV and 272-byte Quad ABIs are
unchanged. The legacy transfer function itself is untouched. Its use for material
emission is retained, so the approved 1.1 material strength and sampled source are
not regraded by this trial. HUD, textures, eye-adaptation timing/settings, source
evaluation and existing halation are not modified by the profile.

Reference profile retains low-light gain and evaluated brightness/saturation,
reduces above-unity contrast 60% toward 1 at full activation, rolls highlights
over .8 through a soft shoulder, and applies the evaluated tint in linear light.
These are bounded visual choices, not a reconstruction of Fallout's HDR chain
or a numerical fit to unaligned screenshots. Legacy is restored with the boolean
false; material diagnostics can remain disabled during the A/B. The world-pass
log reports profile, pass mode and actual application, including raw bootstrap.

Validation: native build, root 36 tests, framework tests (77 material-control
checks), and 70 GPU checks passed. On a synthetic 32-sample grey ramp with evaluated
NV-like tint/grading, legacy matches the independent previous transfer within
5.96046e-7. Aggregate green in low-input samples changes .462221 -> .643299;
fully clipped green samples decrease 13 -> 0. Outputs are finite/monotonic; black
stays black, neutral activation/NV-off/raw bootstrap agree across profiles, and
encoded/linear paths agree within 2.38419e-7. Nonzero material-source energy is
bit-identical when toggling only the world selector. These do not prove an
in-game visual match. A restart is required for the new DLL; afterward the A/B
is a hot-control change.

Built DLL SHA-256:
`ced6b47aeacded175d90af0f30a11a66b4fa49a3e5cf8b83f1fe34d4ba34b623`.
Built shader SHA-256:
`5c0e2380da36739065120bd3e6310382a2bb3a19a10e19d245e16c137d75e7de`.
Definition remains `bf36457bd260f0dbf2d759cb676a9ac85690afb90cd544b8d40379787a0bd902`.
The trial is now installed and all three hashes verified, with the game confirmed
closed. Replaced only DLL, shader and diagnostic control; backups created, 31
protected paths unchanged and 15 resource dependencies verified. Overlay definition,
approved material illumination, textures, archives and cache files were not touched.
The only control change is `nvReferenceTone: true`; material diagnostics remain
disabled, glow remains on, and no diagnostic exposure or height bypass is enabled.
Actual world-profile application/visual match must be checked after launch; the
installation itself is not evidence that the scene now matches the reference.
No commits/tags/pushes. Cache should invalidate the changed source and compile on
the worker once, then reuse it on subsequent loads. The separate optical
bright-pass revision remains open.
  No commit, tag or push for this build.

## Repair and controlled comparison

The working-tree repair restores the GPU test entry, adds scoped pipeline-state
preservation around extraction, and provides a hot-reloaded `nvGlow` control in
`Data/F4SE/Plugins/NativeOverlays/material-debug.json`:

```json
{
  "schemaVersion": 1,
  "enabled": false,
  "owner": "fcNCR.HelmetVisor",
  "nvGlow": "off"
}
```

This does not enable material diagnostic shading. Switch only `nvGlow`:

- `off`: no emission-field draws and no additional material illumination.
- `source-only`: perform extraction/masking/reduction, but do not bind emission
  to material receivers. The NV image must match `off`.
- `on`: enable the same extraction plus receiver illumination.

Missing `nvGlow` defaults to `on` for existing definition opt-ins. The owner
restricts the comparison; omitting it applies the switch globally. The existing
CPU-only watcher polls at 250 ms. Mode changes are logged. This is not a switch
for automatic world-NV replacement, grading, exposure or tint.

New offscreen regression checks render NV, perform masked extraction, verify
that its target pixels are unchanged, then redraw NV without rebinding and
require bit-identical output. This validates the tested GPU sequence, not every
engine/mod interaction or the live evaluated NV parameters.

Fresh validation: native DLL build and both repositories' test suites pass.
The restored focused GPU target passes 24 checks; with the optional authored-asset
probe it passes 27, including the NV-pixel/state isolation checks. Logs are
`/tmp/fo4-nv-isolation-authored-gpu.log`, `/tmp/fo4-nv-isolation-native.log`,
`/tmp/fo4-nv-isolation-root-tests.log` and
`/tmp/fo4-nv-isolation-framework-tests.log`. The earlier exploratory test-driver
reset has been repaired without dropping the remaining prototype tests.

The corrected, reproducible authored probe uses both structural masks, 512x288
material output and a synthetic .6/.1 bright-left/dark-right scene. Its masked
regional green is .407715/.119446. With direct-only diagnostic rendering:

| Receiver | Covered pixels | Pixels with delta > 1e-6 | Mean linear green delta | Peak delta |
| --- | ---: | ---: | ---: | ---: |
| Lower mask | 8,282 | 6,465 | .000921418 | .00518141 |
| Helmet/brow | 8,014 | 7,299 | .000883794 | .00405525 |

Disabling local height visibility gives means .00104407/.000961638, so this
particular synthetic test does not show height tracing extinguishing the light.
These measurements supersede the flawed 32x16 experiment; they do not measure
live field energy or prove perceptual visibility over the normal material pass.
The optional test is in
`third_party/native-overlays/tests/NightVisionGlowAuthoredStudy.inl`; from that
repository run `ACCEPT_MS_LICENSE=1 make check-shaders
SHADER_CHECK_ARGS='--nv-glow-study --nv-glow-assets ../../Data/NativeOverlays'`
when the consumer assets are available at that path. Nothing is copied into the
framework package.

Mode-change logs now include evaluated NV strength/tint/grading and per-receiver
field/b3/t5 binding status, without GPU readback or per-frame logging.

The repaired DLL is now installed with `nvGlow: "off"` and material diagnostic
shading disabled. DLL SHA-256:
`ec80ec4c4bbc7248418e3847e8b7da37da9a6cfb1ead0c711fa0da2954539a0f`.
The already-matching shader and definition were left unchanged. Both replaced
files (DLL and diagnostic control) were backed up; 32 protected paths remained
unchanged and 15 resource dependencies were verified. No archive was modified.
The subsequent in-game check confirmed the repair DLL hash and normal NV
submission. Hot-switched only the diagnostic control from `off` to `source-only`;
the renderer acknowledged it and produced a valid field. Both intended receivers
logged `field=true b3=false t5=false`, as required when extraction is enabled but
material illumination is disabled. Evaluated NV was strength 1, tint
(.3647,.7647,.2980,1), grading (brightness 2, contrast 1.2, saturation 0), with
bootstrap false. This proves activation/binding state, not field energy or visual
identity. The user confirmed that the world image looked the same between
`off` and `source-only` in this view. This does not establish a regression against
the old baseline, nor identify whether scoped state preservation changed anything.

Then hot-switched to `on`. The live renderer reported the same evaluated NV
parameters and `field=true b3=true t5=true` on both structural receivers at strength
1.1. Thus the intended receivers are bound in the live application; whether their
contribution is visibly useful or their sampled field has sufficient energy still
needs checking. The user subsequently confirmed no visible illumination. Current
live mode remains `on` with diagnostic shading disabled.

## Raw-energy / isolated-light diagnostic build

Added owner-scoped `nv-glow-source` and `nv-glow-light` material views. The first
shows the raw reduced field without albedo, normals or falloff; the second shows
only the additional material-light term without world lighting or artistic dark
fill. Both preserve coverage and accept explicit diagnostic exposure. Source view
can display the field in `source-only` mode with zero material gain. World NV and
its eye adaptation are unchanged. Diagnostic selection is retained even when a
fresh engine-light capture is unavailable.

Native build and both repositories' suites passed. Real D3DCompile/ABI validation
and **36 GPU checks** passed, including 9 additional view tests for raw energy,
source independence, isolated light, explicit exposure and disabled behaviour.
The production worker smoke test also passed with the real release compiler
flags (without the test harness's strictness flag). CPU preparation remained
asynchronous; PS compilation took 137.48 seconds under this Wine test environment,
which is not an in-game timing measurement. Persistent caching remains deferred.
The authored synthetic-scene measurement is unchanged: .407715/.119446 source,
mean green .000921418/.000883794 on mask/helmet at direct-only output. This is
not a live field-energy measurement. No production gain or emitter model has
been changed to compensate for the missing illumination.

The diagnostic build is now installed and hash-verified, with the game confirmed
closed. Replaced only DLL, shader and diagnostic control; backed up all three,
verified 31 protected paths unchanged and 15 resource dependencies, no archive
changes. DLL SHA-256:
`59129daedc1336e57ce6062cfef10d2dd42d4c7260f7c4f7bccf37e9c1023076`;
shader SHA-256:
`1a3790aad71a42a0fc253e5c095b349556230921d96a3367af0ff47bc5768c7f`.
Current control: `enabled: true`, owner `fcNCR.HelmetVisor`, mode
`nv-glow-source`, source `all`, exposure 0, `nvGlow: source-only`, `logLights: false`.
The user reported completely black structural output in the raw-energy view.
Installed DLL/shader hashes and source-view selection were confirmed from the
live system. Allocation alone still does not establish nonzero field contents.

Hot-switched only the diagnostic control to `normals` at zero exposure as an
independent display control. The live renderer acknowledged it with NV submitted,
bootstrap false, strength 1 and a valid field. Both receivers logged b3/t5 unbound,
as expected for the ordinary normals view in `source-only` mode. Waiting for the
user to confirm blue/purple normal colours. The user confirmed coloured output,
so the owner/layer diagnostic display works independently of the emission field.

Switched back to raw emission at zero exposure after assets were ready. The live
log confirmed NV submission, bootstrap false, strength 1, field valid, and b3/t5
bound on BOTH receivers. This still does not establish nonzero sampled energy.

A temporary shader-only known-colour probe was tested: `NVGlowPS` returned
constant magenta (1,0,1,1) before structural masking, bypassing NV sampling and
aperture coverage. Masking, mip reduction and the raw-field display remain intact.
The hot reload completed successfully; DLL, control, definition and settings were
verified unchanged. Probe shader SHA-256:
`5868ebb103f8eab59b9b686ed039802d94810b01844d405e6b55feeb8e839ea3`.
That comparison used raw emission, `source-only`, exposure 0, with known colour,
not real NV energy. The user reported **slightly pink**. Thus known nonzero data
can reach the display through masking/reduction, but this does not establish
correct quantitative scaling or nonzero actual extracted energy.

Restored the original diagnostic shader (SHA-256
`1a3790aad71a42a0fc253e5c095b349556230921d96a3367af0ff47bc5768c7f`), then
changed only raw-view exposure to +4 stops (16x). The renderer acknowledged stops
4 and both receiver bindings after the background recompile completed. Current
live view is REAL raw emission, `source-only`, +4 diagnostic stops. World NV,
eye adaptation and production illumination gain remain unchanged. The user
reported **greenish** output at +4 stops. This establishes nonzero actual extracted
energy in that view, but not its numerical magnitude, complete correctness or
whether all intended source pixels contribute.

Next hot-switched to `nv-glow-light`, `nvGlow: on`, still +4 diagnostic stops.
The renderer confirmed unchanged evaluated NV parameters and valid field/b3/t5
on both receivers. This view displays only the added material illumination;
ordinary helmet lighting and readability fill are excluded. Production strength
remains 1.1. The user reported **black** in this isolated-light view. This places
the visually significant attenuation after raw extraction, but does not prove a
numerically zero contribution or identify one factor yet.

Next changed ONLY `directionalVisibilityOff` to true, retaining real NV emission,
actual albedo/normals, falloff, production strength 1.1 and +4 diagnostic stops.
This bypasses local height visibility for this owner-scoped diagnostic. The live
renderer acknowledged the flag, unchanged NV parameters and both field/buffer
bindings. Current view: `nv-glow-light`, +4 stops, height visibility bypassed;
the user still reported **all black**. Height self-shadowing is therefore not the
sole explanation for the invisible contribution. This is a visibility observation,
not a numeric zero test. No NV grading/eye-adaptation change.

## Next: one-shot numeric field measurement

Restored ordinary helmet artwork (`enabled: false`, `nvGlow: on`, exposure 0,
height bypass false) while preparing numerical diagnostics. The temporary magenta
shader is already removed. No world-NV or eye-adaptation settings were changed.

The next build adds an explicit `sampleNVGlow: true` developer opt-in. With an
owner-scoped source/light diagnostic active, it queues the actual 2x1 post-mask
mip into a 16-byte half-float staging texture once per control revision/field
lifetime. Polling on later frames uses `D3D11_MAP_FLAG_DO_NOT_WAIT`; no render-thread
spin or explicit flush, and a two-second timeout logs failure. Sampling avoids the
bootstrap frame. The flag defaults false, and disabling/resetting it releases the
budgeted staging allocation. Numeric logs report raw linear RGBA, unaffected by
view exposure or material strength. This is an explicit diagnostic readback,
not a change to the default GPU-only rendering path.

Native build and both test suites passed, including 71 material-control checks
and 47 GPU checks with the optional authored-assets fixture. GPU checks cover
sample accuracy against independent readback, budget rejection, coalescing,
completed-revision suppression, cancellation, reuse and timeout. The test-only
harness flushes because it has no Present; production does not.

New DLL SHA-256:
`c020bc626ef1a7b2a904a3ed311dc4628dd1b5d4499827a3bc4bf4acd7540f84`.
Shader is unchanged at
`1a3790aad71a42a0fc253e5c095b349556230921d96a3367af0ff47bc5768c7f`.
The numeric build is now **installed and hash-verified**, with the game confirmed
closed. Replaced only DLL and diagnostic control; backed up both, verified 32
protected paths unchanged and 15 resource dependencies. The regular shader,
definition, textures and archives were unchanged. Initial control is enabled,
owner `fcNCR.HelmetVisor`, `nv-glow-source`, `source-only`, exposure 0,
`sampleNVGlow: true`, height bypass false, `logLights: false`. The helmet may look
black again in this zero-exposure raw view; the next check is the numeric log,
not another colour judgement. Launch and activate NV to request the sample.
The first live numeric sample arrived 45 ms after its request, at the first
ready/visible overlay frame (14:51:37.647, control revision 1):

| Region | R | G | B | A |
| --- | --- | --- | --- | --- |
| Left | .0000160932541 | .000060737133 | .000011742115 | .00141811371 |
| Right | .0000162124634 | .0000704526901 | .0000112652779 | .000832557678 |

These are raw, post-mask linear values, before material strength and diagnostic
exposure. Alpha includes aperture/opacity and structural masking; it is **not**
pure geometric coverage. The very low alpha could include the first-frame fade,
so do not treat this sample as steady-state or declare masking the root cause.

Requested a second sample by changing only `note` after the overlay had time to
settle. At the subsequent read the log had not acknowledged the control revision;
the old sample must not be presented as the new one. Waiting for normal gameplay
frames with NV active and the window focused to collect the settled sample.
Use its measured field values with the corrected GPU material probe before
changing emitter placement, falloff or production gain. No cache implemented,
no commit, tag or push.
Do not call the visual fault fixed until the same in-game view passes off versus
source-only. Keep scene, equipment, weather, camera and NV settings unchanged.
If off is already different from the pre-trial baseline, investigate world-NV
state/compilation/compositing independently; do not compensate with glow gain.

After isolation, tune a broad interior-source model against the actual assets,
with correct linear albedo and reconstructed normals. Preserve the existing
Fallout-style materials and NV output. No automatic rollback or live install is
part of this document update.
