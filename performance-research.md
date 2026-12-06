# Overlay performance investigation

## Artwork specialization candidate — built and lab-tested, NOT installed

Candidate DLL `668d4d09…`, HLSL `8580c353…`. No artwork, preset, NV or shading
changes: this targets the measured 13.62 ms artwork draws.

The worker now compiles the shared shader body twice, prefixing the second build
with `NATIVE_OVERLAYS_ARTWORK_ONLY`. Because the world/lens, glass and structural
BRDF blocks are removed **before** HLSL optimisation, the dedicated `PSArtwork`
entry is **519 instructions with 7 temps** versus **5761** in `PSMain`. Ordinary
unlit layers draw with the lean entry; normal-lit, glass, blood and structural
layers keep `PSMain`. If the lean shader cannot be created, rendering falls back
to `PSMain` rather than failing.

Verified with real D3DCompile: the lean entry binds only the Quad 272-byte ABI and
t0/t1 (no engine/NV/halo constant buffers, no cube/emission/scene textures), and
its rendered RGBA is pixel-identical (max error < 2e-5) to the pre-change shader
across all eight legacy effects, both output encodings, four condensation levels
and the shipped grime/cracks/condensation DDS files.

Shader cache gains a sixth bounded slot for this entry with a distinct recipe key
(macro plus source option) so it cannot collide with `PSMain`. Both host suites
(including 53 cache checks) and 185 real-D3D checks pass.

**Not yet measured in game.** Instruction count is not frame time: the artwork
bucket also contains several full-screen transparent layers whose per-pixel
coverage cost is unchanged. A repeat capture decides whether this matters.

## Material bucket — attribution withdrawn

The 11.3 ms "material" figure is **not material shading cost**. Evidence:

1. **Ablation is flat.** Disabling the 8-tap height-occlusion ray, direct
   specular, scene reflection or normal mapping each leaves the bucket at
   11.58–11.62 ms (386± samples each, live). Work that large cannot be removed
   for free.
2. **Hiding the visor changes nothing.** With every layer's `opacity` set to 0
   (definition hash 333731a4, hot-reloaded live) the figures stay at
   11.34 ms material / 11.65 ms interval.
3. **The buckets sum to the interval.** copies 0.058 + artwork 0.099 +
   glass 0.152 + material 11.324 = 11.63 ms. The material group, drawn first,
   absorbs everything from its first timestamp until the last overlay draw
   completes — including waiting for the game's own frame to finish and for
   present.
4. **The distribution is a cadence, not work.** p95 11.698 against mean 11.646.
   By contrast the GPU-bound 24.99 ms baseline varied with scene content.

Conclusion: after the artwork specialization the overlay went from GPU-bound at
~25 ms (~40 fps) to frame/present-bound at ~11.6 ms (~86 fps). Our remaining
draw cost is ~0.31 ms per frame (copies .058, artwork .099, glass .152). Treat
the first draw group's timestamp as "frame start" and never as that group's own
cost; a later optimization should split the interval into per-group spans rather
than re-reading this field.

Practical consequence: further shader micro-optimization has no measurable
headroom left. Any remaining first-person hitching must come from elsewhere
(CPU submission is 0.26 ms, engine lighting 0.14–0.23 ms, uploads 0).

## Artwork specialization — MEASURED, large win

Installed DLL `668d4d09…` / HLSL `8580c353…`; live capture camera 0, 1920x1080,
NV=false, epoch 3, 590 samples, no query failures or dropped detail.

| Scope | Before (artwork off) | After | Change |
| --- | ---: | ---: | ---: |
| GPU overlay interval | 24.988 | **12.091** | **-12.90 ms** |
| Artwork draws | 13.623 | **0.099** | **-13.52 ms** |
| Material draws | 11.150 | 11.772 | +.62 ms |
| Glass draws | .157 | .161 | unchanged |
| CPU engine lighting | .221 | .226 | unchanged |
| CPU submit | .351 | .355 | unchanged |

The three artwork layers still draw (per-layer buckets .031/.043/.024 ms), so the
cost did not vanish by skipping them: 519 instructions versus 5761 removed almost
the whole per-pixel cost of the transparent full-screen layers. The material
gain is within normal scene variance.

Cold start after a shader change necessarily rejects five cache records and
recompiles on the worker (PS 7.25 s there, never on the render thread); later
launches hit the cache. Resident 262.337 MiB, cache 115.084 MiB, budget 1024 MiB,
lighting reads 4783 calls / 7 OS queries / 4777 hits.

Lesson: **shader complexity, not draw count or CPU work, dominated our overlay
GPU cost.** Material draws (the normal-lit BRDF path) are now the largest single
item at 11.77 ms and are the next candidate.


Candidate DLL `9c29ac63704866065ce84523883f96e1b7d52894b1ccc554e80bd7b3024bb34f`.
No shader, artwork, hit-source or lighting-equation changes. Release default budget
remains 256 MiB; the user's prepared startup settings select 1024 MiB and preserve
all existing switches (including bloodProbe=true). This is a ceiling, not a
reservation or VRAM telemetry; cache bound remains 128 MiB.

### Implementation

- Lighting validation caches up to 32 positive readable-region bounds for ONE
  capture, in thread-local state. No engine values or object ownership are cached.
  Both start/end clear it; lock writes receive fresh OS permission checks.
- Leaf guarded reads return false on faults rather than escaping past C++ lock
  cleanup. Permissions are not lifetime proof. The actual Windows fixture tests
  invalidation inside a capture, inaccessible/cross-region pages and overflow.
- The fixture returns identical bytes for 100 repeated reads with **1 OS query
  cached versus 100 uncached**. This validates mechanism, not the live speedup.
- Added separate bounded timestamp windows for material, glass, artwork, auxiliary
  extraction and optical halo draws, plus their subtotal. More than 16 draws drops
  that frame's detail sample (reported), never labels a partial sum as complete.
  Existing total/copy intervals remain separate. Subgroup windows include only
  frames containing that group, so their independently rolling means must not be
  added as if they were one matched frame. No runtime Flush/wait/Sleep.
- Reports now include actual budget, material capture status/allocated size, read
  validation calls/OS queries/cache hits, and subgroup overflow. Removed duplicate
  nested CPU-copy timing; old CPU-copy statistics are not directly comparable.

### Validation and caveats

Native build and both host suites pass (40 consumer tests, 38 settings checks).
Real-D3D study passes 118 existing GPU checks plus the new memory/query fixtures.
The SDK fixture was corrected from /EHsc to **/EHa**, matching the production
plugin: the forced page-fault test exposed that /EHsc did not catch the load.
The test was not removed; within-capture invalidation now passes, as do fresh
write checks, thread isolation, copy/draw query pairing and detail overflow.

No speedup or budget-failure fix is claimed before deployment and recapture.
Increasing the cap may restore the missing material pass and change output/work;
compare against the approved appearance. Raw permissions do not prove engine
object lifetime or the renderer capture phase. Prior GPU hang remains unattributed.

### Deployment / comparison

Install matching DLL plus prepared `build/perf-settings.json` (private build
output) as Data/F4SE/Plugins/NativeOverlays/settings.json, **game closed**, with
backup and after-write verification. Startup settings require restart. Do not copy
new settings over the old strict parser alone. Update the private profile helper's
expected DLL hash only after verified deployment.

Installed on user request with both after-write hashes verified. Local settings
hash `affcddb4…` selects 1024 MiB and read caching; all prior switches preserved.
Private profile helper now pins the verified new DLL. Backup retained. Profiling
is not armed yet; no live speedup or material-capture success is claimed.
No commits, tags or pushes.

Repeat the same FP/NV-off view first, then FP/NV-on. Verify materialStatus and
successes/failures at 1024 MiB before interpreting timings. For a strict cache-only
A/B, restart with the same 1024 MiB ceiling and lightingReadCache=false; do not
change visual settings. Baselines below remain historical, not directly matched
NV-on shader work because material capture was failing there.

## Structural shader rewrite — 12.82 ms to 2.48 ms

Root cause: `MaterialHeightVisibility` marched **eight height samples unrolled per
light** (key + fill), which inflated the structural pixel shader to roughly 6000
instructions on a 1080p full-screen pass. The pass was ALU/occupancy bound, not
bandwidth bound: sampling coarser mips made it *worse* (12.82 -> 16.47 ms), which
falsified the texture-cache hypothesis.

Two changes, no visual intent:

- the `[unroll]` march became a real `[loop]`, with `fwidth` hoisted out
  (`uvFootprint`, `heightFootprint`, `slopeFootprint`) because gradients are illegal
  inside divergent flow control;
- the mip level is derived arithmetically from the texture extent instead of a
  `GetDimensions` call per light per pixel.

`make check-shaders-d3d`: structural instructions 5965 -> **4369** (-27%).

Measured on the same scene, first person, NV off, 1920x1080, 649 samples:

| Scope | Before | After |
| --- | ---: | ---: |
| GPU interval with copy | 12.822 | **2.483** |
| GPU draw subtotal | 12.766 | 2.382 |
| `interior-albedo` (Material1) | 6.671 | **0.969** |
| `brow-albedo` (Material2) | 5.760 | **0.983** |
| glass draw | 0.157 | 0.263 |
| artwork draws (3 layers) | 0.096 | 0.167 |
| copies | 0.055 | 0.100 |

Total first-person overlay cost fell by about 10.3 ms (-80%); the user confirmed the
frame rate "looking good now". Instruction count alone does not explain the size of
the win: unrolling also drove register pressure and occupancy, so the loop is what
mattered. Half-resolution passes and merging the two albedo layers remain unstarted
and unnecessary after this result.

## After-change capture — first person, NV on

Same 9c29ac63 build and 1024 MiB/read-cache settings, 1920x1080, camera 0 and
NV=true throughout. Epoch 5, **11:23:50.782–11:24:20.821**. 556 submitted/completed
GPU samples, zero query/draw-detail failures or dropouts. Reference profile and
optical pass applied before capture; no blood marks/jobs/staging/uploads. Automatic
stop followed by explicit profile=false; full log/metadata archived outside Git
as profile-after-first-person-nv-on.*. Earlier crashes were not investigated
further at user request: user disabled RuntimeBaker (not independently attributed).

Final rolling-256 timings, mean / p95 / max (ms):

| Scope | Mean | p95 | Max |
| --- | ---: | ---: | ---: |
| CPU submit | .408 | .499 | .662 |
| CPU engine lighting | .233 | .296 | .457 |
| CPU copy calls (1112 intervals for 556 draws) | .009 | .020 | .028 |
| GPU boundary with copy | 25.650 | 25.849 | 25.968 |
| GPU draw subtotal | 25.567 | 25.768 | 25.879 |
| GPU material draws | 11.385 | 11.555 | 11.620 |
| GPU artwork draws | 13.612 | 13.695 | 13.745 |
| GPU glass draws | .157 | .184 | .241 |
| GPU auxiliary draws | .324 | .358 | .401 |
| GPU halo draws | .090 | .094 | .154 |
| GPU copies (summed per sampled draw) | .072 | .078 | .138 |

**Material capture restored:** 556/556 successes, no failures, status=ready,
10.546 MiB. Optical clean-scene capture also 556/556, no failures, 7.910 MiB.
Estimated resident 262.337 MiB, cache115.084 MiB, against1024MiB ceiling. The
complete path now exceeds the old256MiB cap; the added10.546MiB material target
also matches the difference from the earlier251.790MiB incomplete NV path. This
strongly supports the budget explanation rather than format incompatibility.
It does NOT mean1GiB was allocated or that a higher cap is a general FPS fix.

Latest lighting capture: 4736 guarded calls,7OSqueries,4730hits. CPU lighting stays
near .23ms with NV; GPU remains around25.65ms. Within these two after-change runs,
NV-on boundary is .662ms above NV-off and includes the now-successful full path;
this is an observed comparison, not an isolated theoretical NV cost or FPS delta.
Material and artwork draws remain overwhelmingly dominant. Focus next on individual
art layers and transparent-pixel work before retuning shadows/specular/illumination.
No code, visual controls or assets changed during the captures; profile only.

## After-change capture — first person, NV off

Installed DLL `9c29ac63…`, settings 1024 MiB / lightingReadCache=true; same shader,
1920x1080 target, camera 0 and NV=false throughout. Epoch 4,
**11:16:56.335–11:17:26.360**, 493 submitted/completed GPU samples. Profiling
ended automatically; request explicitly reset false and full log/metadata archived
outside Git as profile-after-first-person-nv-off.*. No blood marks, jobs, staging,
uploads, query failures, invalid samples or detail overflow.

Final rolling-256 timings, mean / p95 / max (ms):

| Scope | Mean | p95 | Max |
| --- | ---: | ---: | ---: |
| CPU submit | .351 | .447 | .704 |
| CPU engine lighting | .221 | .289 | .328 |
| CPU copy calls | .017 | .023 | .030 |
| GPU boundary with copy | 24.988 | 25.121 | 27.026 |
| GPU draw subtotal | 24.932 | 25.063 | 26.968 |
| GPU material draws | 11.150 | 11.233 | 11.884 |
| GPU artwork draws | 13.623 | 13.762 | 14.915 |
| GPU glass draws | .159 | .184 | .218 |
| GPU copies | .055 | .058 | .119 |

No auxiliary/halo draw samples with NV off. All subgroup frames match this capture
and detailDroppedFrames=0. Latest lighting capture: 4626 guarded reads, **7 OS
queries, 4620 positive cache hits**. Material capture status=ready, 10.546 MiB,
493 successes / 0 failures. Estimated resident 253.343 MiB, cache 115.084 MiB;
1024 MiB is a ceiling, not actual usage. Warm startup had 5 shader-cache hits and
zero compile times, before the measurement.

Compared to earlier NV-off means, CPU submit is .351 vs4.476 ms and engine lighting
.221 vs4.359 ms (~95% lower observed lighting time). The measured query reduction
supports the intended optimization. This is **not a strict cache-only A/B**:
RuntimeBaker was disabled by the user between runs, the resource ceiling changed,
and identical scene state was not independently established. Do not assign the
whole change solely to one code path or derive an FPS delta.

The GPU burden remains ~25 ms, with the narrow draw scopes accounting for nearly
all of it, rather than only the broad boundary. Artwork and structural material
are the next targets (13.623 and11.150 ms), not the cheap glass/copy scopes. The subsequent
NV-on capture above verified the previously missing material path.
Do not change approved shading before isolating layers/transparent overdraw.

## First live baseline — first person, NV off

Diagnostic DLL `b92e703c…`; shader `b6c6ceb3…`, preset `3ac8fdb3…`, blood atlases
unchanged. Game log capture **01:35:32.238–01:36:02.261**. Camera 0 and NV=false
at every five-second report; target 1920x1080. The user was asked to keep a fixed
view and avoid combat. Scene immobility was not independently verified.

The capture ended automatically and `profile` was explicitly reset false. No
visual settings, code or game assets changed during collection. Full log and
metadata are archived outside Git, including the preceding warm-cache startup.

Final report, **recent 256 samples**, not a whole-session mean:

| Instrumented scope | Mean ms | p95 ms | Max ms |
| --- | ---: | ---: | ---: |
| CPU submit / DrawLayers | 4.476 | 5.548 | 6.481 |
| CPU engine-lighting capture | 4.359 | 5.434 | 6.370 |
| CPU copy calls | .019 | .025 | .029 |
| GPU overlay timestamp interval, with copy | 25.902 | 26.217 | 26.377 |
| GPU copy intervals, summed per sampled draw | .054 | .062 | .113 |

649 submitted draws, 648 completed GPU samples. GPU available; dropped, invalid,
query failures and render fault all zero. There were 649 successful material-scene
copies and zero copy failures. No optical scene-copy requests, texture upload jobs,
definition jobs, staged instances or CPU-ready texture bytes during this window.
Blood reports show marks=0; this is not a measurement of blood drawing cost.

Estimated resident resources were 253.343 MiB (cache 112.501 MiB), close to the
plugin's own 256 MiB budget. This is **not measured total VRAM use**, nor proof of
VRAM exhaustion or eviction churn: jobs/queues were empty during the capture.
Startup was warm: five cache hits, zero shader compile times; worker I/O 25.262 ms
and one-time pipeline setup 5.305 ms precede the capture and are not steady-state
frame costs.

### Conclusions supported so far

- There is a large interval inside the instrumented overlay boundary even with
  NV off and no blood marks. This supports investigating general FP cost.
- Engine-lighting capture accounts for approximately 97% of the measured CPU
  submit duration. Inspect that capture before blaming blood/shader compilation.
- The measured material copy itself (.054 ms GPU) does not explain the much larger
  25.902 ms overlay interval; the existing copy was previously absent from copy
  metrics but is not the dominant measured interval here.
- These CPU/GPU intervals overlap. **Do not add them, subtract them from an FPS
  budget, or call the GPU interval pure pixel-shader cost.** Timestamp intervals
  can include submission gaps/queue effects; further isolation is needed.
- Shader metadata filesystem checks per visible draw remain a source-review
  candidate, but their isolated cost has not been measured.

## Second live baseline — third person, NV off

Separate epoch 5, **01:39:56.595–01:40:26.616**. Every report has camera=8,
NV=false and zero overlay submission, engine-lighting, copy and GPU sample counts.
No material or optical copies, jobs, staging or query failures. `gpuAvailable=0`
here means no overlay GPU sample was issued, not that GPU timing failed. Profile
request reset false and full log archived outside Git after automatic completion.

This confirms the native camera gate bypasses the expensive measured draw/lighting
path in third person. It is **not a measured 0 ms total plugin cost**: update ticks,
watchers, hooks and diagnostic reporting outside those scopes still run. Do not
subtract missing-sample zeros from the FP interval as an FPS delta. The resource
peak counter still reports 253.343 MiB and cache 112.501 MiB; no new residency
samples were collected while hidden, and hiding does not unload the cached assets.

## Third live baseline — first person, NV on

Separate epoch 6, **01:43:40.372–01:44:10.408**. Camera 0, NV=true at every
report, target 1920x1080. Reference tone is applied and the optical pass reports
submitted. Warmup NV bootstrap transitions precede the capture. Request reset
false and full log archived after automatic completion.

Final rolling-256 means/p95/max (ms): CPU submit **5.401/5.851/6.821**,
CPU engine lighting **5.262/5.704/6.671**, CPU copy calls .005/.010/.174,
GPU overlay interval **26.686/26.794/26.855**, GPU copy sum .022/.024/.033.
728 submitted draws, 727 GPU results; no dropped/invalid/query-failure/fault flags.
No upload jobs, definition work, staging, blood marks or CPU-ready texture bytes.

**Important failed-path discovery:** optical clean-scene capture succeeded on
728/728 attempts (7.910 MiB), but material-scene capture succeeded **0/728**, with
728 failures. NV-off had 649/649 material successes. Thus this is NOT an identical
material-rendering path with only NV added. Do not interpret the ~.78 ms difference
between mean GPU intervals as the isolated cost of NV.

Estimated resident 251.790 MiB, cache 112.501 MiB, against a 256 MiB plugin budget.
MaterialScene.cpp rejects budget before copying and the renderer's
`MaterialSceneMustYield` policy can yield material capture to higher-priority
resources. A 1920x1080 mip chain
requires at least 11,058,620 bytes (10.546 MiB) at 4 Bpp; an 8 Bpp target needs
more. Resource competition is a strong candidate, but the live profiler does not
currently print MaterialScene.status, so **budget is not yet a proven failure
reason**. Failure could also be format/support/allocation. This is a correctness
issue as well as a performance-comparison limitation; do not merely raise the cap.

### Next work

1. Capture the material failure status and inspect resource priorities/accounting.
2. Isolate engine-lighting CPU capture, which dominates both FP captures.
3. Narrow GPU artwork/copy/CPU-submission intervals before blaming the shaders or
   changing approved lighting. CPU/GPU timings overlap; no derived FPS claims.
4. Perform a separate deliberate player-hit window with profiling off to establish
   whether TESHitEvent delivery actually occurs for confirmed damage.

The capture uses the existing non-waiting timestamp/disjoint ring (DONOTFLUSH),
with five-second reports. It is not a measurement of total game FPS, every plugin
callback, or the whole machine. No optimization or public release is justified
by a single uncontrolled view alone.

## Hit-source observation during this session

Listener registration/recheck logged at startup and load boundaries. From
01:33:53 through the baseline, sessionActive=true and wanted=true, but all-callback
count remains zero (therefore also player/accepted counts). This rules out a
*recorded* callback being lost at a later target/damage gate; it does not prove a
notification should have happened during the deliberately combat-free capture.
A separate deliberate-hit window is required. If a confirmed hit still gives
callbacks=0, investigate source/registration/engine event production, not the
physical-damage predicate or rendered colour. Do not revive unsafe global scans.
