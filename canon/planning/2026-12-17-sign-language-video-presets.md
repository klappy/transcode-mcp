---
title: Sign-language video presets — spend bits on hands, face and text, not the static backdrop
date: 2026-12-17
status: working
mode: planning
derives_from: canon/planning/2026-10-04-sovee-video-policy-correction.md
complements:
  - canon/planning/2026-10-05-natural-video-budget-frame-rate.md
  - canon/planning/2026-10-05-lazy-video-sources.md
  - canon/planning/2026-10-05-video-cadence-cap.md
  - canon/values/project-goal.md
---

# Sign-language video presets — spend bits on hands, face and text, not the static backdrop

> Sign-language Bible video (first case: the Indian Sign Language Bible, ISLV) differs from the FIA natural-scenery sources. It has one chroma-keyed signer on a smooth gradient, a fixed on-screen verse label, no camera motion and no cuts, and runs 4–18 minutes per chapter from 4K60 VP9 masters of 0.23–1.25 GB. Propose a separate `sign` preset family, not a change to the FIA profiles. The bounded experiment below measures, one variable at a time: the lowest budget rung that keeps handshapes, face and text legible; 30 versus 60 fps for signing motion; a backdrop-aware encoder ablation (banding and text); and long-GOP seek cost. A separate source class is also needed, with larger source, output and time limits, plus an approved host. No runtime, profile, allowlist or deployment change is authorized by this document.

## Summary — Why a separate family and what must be measured first

The service's lazy video path currently refuses these sources for four independent reasons:

- **Host.** Local or YouTube-derived files are not under `VIDEO_SOURCE_ALLOWED_PREFIXES`.
- **Source size.** The lazy ceiling is 256 MiB; 12 of the 13 Daniel files exceed it.
- **Time limits.** The 120 s source, 300 s encode and 600 s job limits are not credible for decoding 4K60 VP9 over 4–18 minutes with a two-pass encode.
- **Output size.** The 60 MiB output cap is exceeded by Large for any chapter longer than about 10 minutes (7 of 13).

Fixing those is mechanical. Choosing *settings* is the real decision, and the content gives strong reasons to expect a lower budget than FIA's natural-video interpolation (`450000 × (height/720)²`):

- In a 5-minute motion map, 46% of the frame stays under 1% pixel activity, and mean activity is 6.9%.
- All motion sits in a central head-and-hands box.
- There are no scene cuts, so the R−2 borrowed budget is spent almost entirely on the signer.

Two risks pull the other way:

- Fast handshapes and fingerspelling need temporal resolution.
- A smooth gradient bands at low bitrates, and a small white-on-black verse label must stay legible.

The experiment therefore isolates budget, frame rate, encoder tuning and GOP, each against a pinned control. A preliminary local A/B already showed that encoder tuning alone is a small effect, so tuning is not where the savings come from. Rights must be recorded before any ISLV source is hosted.

## Source observations (measured 2026-12-17, local, not service evidence)

| Item | Value |
| --- | --- |
| Channel | "Indian Sign Language Bible (ISLV)", YouTube `UCzXhzEYY6jgRRj8VNDJg4Sw`, 4,201 videos |
| First case | Daniel, 13 videos (intro plus 12 chapters), uploaded May–June 2026, 3:59–18:17 each, 2 h 35 min total |
| Master format retrieved | VP9 Profile 0, 3840×2160, SAR 1:1, 60 fps CFR, yuv420p bt709; Opus 48 kHz stereo; MKV |
| Master sizes | 228,787,980–1,254,384,645 bytes (≈1.0 MB/s) |
| Pinned excerpt source | Daniel 1, YouTube `Trlm_0WBNfM`, SHA-256 `327be740b97cd959a04472a8ea5a51e664449e1949d583970849c11c55eb70e0`, 380,590,177 bytes, 6:58.26 |
| Layout | Chroma-keyed signer centered; cyan→blue gradient backdrop; persistent verse label ("Daniel 1:5") white on black, top right |
| Motion (60–360 s, 30 fps, 192×108 luma, \|Δ\|>6) | Mean 6.9% active; 46% of the 8×6 grid cells <1% active; peak 37% in the upper-center cell (head and hands) |
| Audio | Present (ambient or silent), not part of the signed message; see audio note below |

The YouTube-derived files are working proxies of the producer's masters, not the masters themselves. A qualified recipe must eventually pin a producer-supplied master or an approved-host copy whose rights are recorded, just as FIA's a13 pins its reviewed rights record.

## Proposed preset family and source class

**Family.** `sign-xsmall`, `sign-small`, `sign-medium`, `sign-large`, `sign-xlarge` reuse the existing raster rungs (576×320, 864×480, 960×544, 1280×720, 1616×912) and the closed size vocabulary. Only the budget, cadence and encoder fields differ. The FIA profiles, routes and cache identities stay byte-identical.

**Source class.** This is `sign-language-v1` (proposed values to be set from Stage 0 timing, not now):

- Lazy source ceiling of about 1.5 GiB.
- Output ceiling sized from the longest chapter at the chosen budget, plus headroom.
- Encode and job deadlines derived from the measured Stage 0 wall time on the service container, not on this Mac.

If those deadlines exceed what one container job should hold, the alternatives to measure are:

- (a) a one-time intermediate decode/downscale of the 4K60 master to the largest delivered raster, cached as the source of all rungs;
- (b) segmenting the job.

Neither is pre-selected.

**Host.** An R2 bucket for sign-language masters added to `VIDEO_SOURCE_ALLOWED_PREFIXES`, only after rights are recorded.

**Audio.** The signed message is visual. The audio policy (keep, mono-minimum, or drop) is an explicit operator decision. It is not inherited from FIA's proportional audio rule, which assumes spoken narration.

## Preliminary local A/B (diagnostic only — confounded, not qualification)

Setup:

- 120 s of the pinned excerpt (60–180 s), decoded once to lossless FFV1 at 30 fps for each raster.
- Video only, two-pass libx264, GOP 900, scenecut 60, maxrate = 2× target, buffer = 4× target.
- VMAF scored against that lossless reference on three views: the full frame, the signing region (center 60% × 90%), and the verse label (4× upscaled crop).

Settings that changed together (the confound): candidate `sl` used preset `slow` plus `aq-mode=3, bframes=5, ref=5, deblock=-1,-1, psy-rd=0.8:0.15, me=umh, subme=9, rc-lookahead=60`, while control `fia` used preset `medium` with defaults.

| Case | Raster | Target | Bytes (video) | VMAF full | Signing region | Text label |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| fia_m | 960×544 | 380k | 5.47 MiB | 74.86 | 66.66 | 86.59 |
| sl_m | 960×544 | 380k | 5.46 MiB | 75.61 | 67.75 | 88.63 |
| sl_m75 | 960×544 | 285k | 4.10 MiB | 73.06 | 64.48 | 84.16 |
| fia_xs | 576×320 | 133k | 1.94 MiB | 71.95 | 64.62 | 80.30 |
| sl_xs | 576×320 | 133k | 1.93 MiB | 73.24 | 65.85 | 83.61 |
| sl_xs75 | 576×320 | 100k | 1.47 MiB | 69.42 | 61.16 | 74.72 |

Readings, with limits:

1. Tuning plus a slower preset buys about 1–1.3 VMAF full frame and up to 3 on the text label at equal bytes. That does not pay for a 25% budget cut, so it is not the lever for size.
2. The signing region scores roughly 8 points below the full frame at every rate, because the static backdrop inflates full-frame VMAF. **Full-frame VMAF is the wrong acceptance metric for sign language**, and acceptance must use region-weighted metrics plus human review by signers.
3. The VMAF scores are measured against a 30 fps reference, so they cannot judge 30 versus 60 fps. Stage 2 needs a 60 fps reference and human review.
4. These rates are the current FIA medium/xsmall targets, not the natural-budget interpolation. They are diagnostic only.

## Operator direction and first frame-rate measurement (2026-12-17)

Operator direction: interframes (partial P/B updates) and long GOPs make higher frame rates affordable, so the sign family should favor smoother video. That reverses the FIA default here. The `integer-divisor-max30-v1` cadence policy (60 → 30) would need a sign-family exception, such as `integer-divisor-max60`. That is a proposal, not yet a change.

Local measurement, same 120 s excerpt, 960×544, preset `medium`, FIA defaults, GOP 30 s (900 frames at 30 fps, 1800 at 60 fps). The reference is lossless at 60 fps. The 30 fps outputs are frame-doubled for scoring.

| Case | Bytes (video) | VMAF full | Signing region | Text label |
| --- | ---: | ---: | ---: | ---: |
| CRF 23, 30 fps | 8.96 MiB | 83.49 | 78.12 | 92.18 |
| CRF 23, 60 fps | 10.26 MiB (**+14.5%**) | 81.51 | 75.20 | 89.37 |
| 380k, 30 fps | 5.47 MiB | 80.30 | 73.63 | 86.64 |
| 380k, 60 fps | 5.54 MiB | 76.24 | 68.45 | 79.71 |
| 440k, 60 fps | 6.39 MiB | 77.85 | 70.49 | 82.93 |
| 500k, 60 fps | 7.23 MiB | 79.20 | 72.05 | 85.36 |

Readings:

1. The operator's premise holds for encoder effort. At the same CRF, doubling the frames adds only 14.5% bytes, because the static backdrop is almost all skip blocks.
2. Matching 30 fps *per-frame* detail at 60 fps costs more. By linear extrapolation from 440k/500k (not measured), the signing region needs about 560k, roughly +45%.
3. VMAF scores per-frame spatial fidelity and largely ignores temporal smoothness. It cannot credit 60 fps for smoother handshape transitions, so the ~+15% to ~+45% range brackets the real cost.
4. The choice of rate between those bounds needs signer review of the clips. Locally they are in `~/ISLV-YouTube/review/`: a 30 fps 380k vs 60 fps 500k side-by-side, plus the full 120 s encodes.

Stage 2 below therefore becomes: 60 fps at three budgets (×1.15, ×1.3, ×1.45 of the selected 30 fps budget) against that 30 fps control, accepted by signer review, with objective scores used only to explain the trade.

## Resolution overshoot on sign content (2026-12-18, local)

Operator reminder: round the resolution up and the bitrate down. At the expected size, a higher-resolution and more compressed canvas should look better than the player-fit resolution at a slightly higher bitrate.

The source for these runs is a lossless 1616×912 reference of the same 120 s excerpt. Each output was scaled with Lanczos to the viewing size and scored against a lossless reference at that size. Text-crop magnification differs between the two tables (4× at 60 fps, 2× at 30 fps), so text scores compare only within a table.

**60 fps:**

| Encoded canvas | Target | Bytes | Sign @544 view | Text @544 | Sign @912 view | Text @912 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 960×544 (player fit) | 500k | 7.23 MiB | **72.06** | **85.03** | **60.65** | 71.99 |
| 1280×720 | 450k | 6.59 MiB | 68.94 | 80.23 | 57.21 | 76.75 |
| 1616×912 | 450k | 6.69 MiB | 65.55 | 80.44 | 53.43 | **79.21** |
| 1280×720 | 380k | 5.61 MiB | 65.65 | 77.56 | 52.75 | 73.56 |

**30 fps, equal bytes:**

| Encoded canvas | Target | Bytes | Sign @544 | Text @544 | Sign @912 | Text @912 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 960×544 | 380k | 5.47 MiB | 73.65 | 92.97 | 62.23 | 72.95 |
| 1280×720 | 380k | 5.49 MiB | 72.18 | 92.65 | 61.24 | **81.80** |

Readings (objective scores only; human review is pending):

1. The overshoot pays off clearly where the picture is **static**. The verse label viewed on a larger or high-DPR display scores +5 to +9.
2. On the **moving signer**, the overshoot is roughly break-even at 30 fps (−1 to −1.5). At 60 fps on these budgets it loses 3–6 points. Both measures spread the same bytes over more samples, so they compound on the region that carries the message.
3. VMAF is not trained on sign language and ignores temporal smoothness. These numbers cannot reject the operator's visual claim on their own. Review clips are in `~/ISLV-YouTube/review/`; `daniel1_544v720_60fps_side_by_side.mp4` shows 960×544 at 500k against 1280×720 at 450k.
4. Experiment consequence: the sign family must decide **jointly** how much of the budget goes to frame rate and how much to canvas overshoot. Stage 1 and Stage 2 below should run as a small grid (canvas {fit, fit+1} × fps {30, 60} × budget {R−2, R−1}), judged by signers at the real phone player size and DPR, not as two independent stages.

## Temporal settings are declared in seconds, not frames (operator direction 2026-12-18)

The sign family declares every frame-counted encoder control as a duration and derives frames as `round(seconds × outputFps)`. Doubling the frame rate then preserves temporal reach and does not silently halve it. The existing cadence check already does this for GOP (`keyint === fps × 30`). The sign family extends the same rule:

| Control | Declared as | 30 fps frames | 60 fps frames |
| --- | --- | ---: | ---: |
| GOP (`keyint`) | `gopSeconds` = 30 s (operator decision 2026-12-18; 10 s with scene detection is the known alternative if seek cost requires it) | 900 | 1800 |
| `rc-lookahead` (mbtree planning window) | `lookaheadSeconds` = 1.33 s (x264 default 40 frames at 30 fps) | 40 | 80 |
| Reference frames (`ref`) | `refSeconds` = 0.1 s | 3 | 6 |
| `bframes` | `bframesSeconds` = 0.1 s | 3 | 6 |
| `cplxblur` (QP smoothing before curve compression) | `cplxblurSeconds` = 0.67 s (x264 default 20 frames at 30 fps) | 20 | 40 |
| `qblur` (QP smoothing after compression) | `qblurSeconds` = 0.017 s | 0.5 | 1.0 |
| `min-keyint` | stays 1 frame (a keyframe is allowed at any genuine cut) | 1 | 1 |

`merange` scales the other way: it is pixels *per frame*. At a higher frame rate it needs less range, and on an overshoot canvas more. The rule is `ceil(pixelsPerSecond × height / 544 / fps)`, with a floor of 16 (the x264 default), because a smaller range saves little time and risks missing fast fingerspelling.

Measured value on this content (960×544, 60 fps, 450k): time-normalizing `rc-lookahead` 40→80 and `ref` 3→6 changed the signing-region VMAF 70.80 → 70.95, the same bytes. The rule is adopted for consistency across frame rates, not as a compression gain.

Decoder limits still apply: H.264 Level 4.x caps the decoded picture buffer, so derived `ref` is clamped to what the declared level allows at the canvas size. At 60 fps: 960×544 is Level 4.1 (max 16 refs), 1280×720 is Level 4.1 (max 9), and 1616×912 needs Level 4.2 (the frame rate exceeds 4.1's macroblock rate; max 6 refs). The VBV buffer is already in bits (time-based) and scenecut is a threshold, so neither scales.

## Settings screen — documenting and testing the encoder controls nobody tuned (2026-12-18)

Operator direction: the cookbook optimized only the controls it names (budget, raster, GOP, scenecut, preset). The rest of x264's settings were never tuned for this service. The operator tuned many of them years ago at Sovée, and they should be documented and tested. Hundreds exist. The working catalog is `experiments/video-sign-settings/catalog.json`: about 45 controls with about 140 candidate values, grouped as preset/tune, frame type, rate control, analysis, loop filter and prefilter. Each control carries its unit, the time-normalized rule and a hypothesis.

Method: one-at-a-time against a pinned control, then confirm the winners on the full excerpt, then a combination run. Results are judged on signer-region and label VMAF plus encode time, and finally by signers. **H.264 remains the delivery codec.** HEVC Main and Main10 run as baseline rows only, at the same target.

Comparison so far (120 s excerpt, 960×544, 60 fps, 450k unless noted): tuned x264 scored 71.83 sign / 84.34 text at 6.48 MiB. HEVC Main10 scored 71.76 / 89.18 at 6.54 MiB, and 66.51 / 84.66 at 300k (4.38 MiB). On this content HEVC is about equal for the signer at the same bytes and does not hold up at a third fewer. Its gain is concentrated on the static label.

First screen signal (30 s cut): `aq-mode=0` beat the default `aq-mode=1` by +1.4 sign and +5.5 text at the same rate. Adaptive quantization diverts bits toward the flat backdrop, which this content does not need.

## Bounded experiment (each stage isolates one variable)

Common conditions for every stage:

- Same pinned excerpt and time range, pinned ffmpeg and libx264 identity, Lanczos scaling, two-pass ABR, yuv420p, and min-keyint 1.
- The canon's ±5% achieved-rate gate per job and the 1% paired-payload gate per pair (`2026-10-05-natural-video-budget-frame-rate.md`).
- Video-only scoring, with audio held identical by hash where it is muxed.
- At most 30 minutes per active window and bounded disk, following that document.

| Stage | Variable | Pairs | Held constant |
| --- | --- | --- | --- |
| 0 | Baseline | Current lazy `small`, `medium`, `large` on the excerpt (30 fps by the integer-divisor cadence rule, FIA encoder defaults). Record wall time per pass for 4K60 VP9 input. | Everything |
| 1 | Budget rung | At 960×544 and 576×320: the FIA target, then R−3 and R−4 equivalents (`450000 × (h/720)² × {1, 0.56, 0.31}`) | 30 fps, FIA encoder settings |
| 2 | Frame rate | Stage 1's lowest legible budget at 30 fps vs 60 fps | Budget, raster, encoder |
| 3 | Encoder ablation | One change at a time against preset `medium`: `aq-mode=3` (gradient banding), then `deblock=-1,-1` (text and edges), then preset `slow` | Budget, fps, GOP |
| 4 | GOP and seek | GOP 30 s vs 10 s at the selected settings; seek-to-decoded-frame latency on a phone-class player | Everything else |

Acceptance for each stage:

- Signing-region and text-label VMAF, plus banding inspection of the gradient.
- Above all, **review by Deaf signers or ISL interpreters**: handshape, fingerspelling, non-manual (facial) markers and label legibility, at the actual player size.
- Objective scores alone cannot accept a sign-language rendition.

## Out of scope and open items

- HEVC/AV1 (see `2026-10-05-modern-codec-comparison.md`) stays separate. Any codec change is its own proposal.
- Region-of-interest encoding (zones or a custom quant map) is not proposed. Stage 3 tests only standard controls, because x264's mbtree is expected to capture most of the static-region saving automatically.
- Producer masters from Bridge Connectivity Solutions, if obtainable, would replace the YouTube proxies as the pinned sources.
- Rights and permission to host ISLV content must be recorded before any approved-host upload.
- The offline ISLV app's download service (com.islbiblemobile.app) returned HTTP 503 on 2026-12-17. That is unrelated to this service, but it is the delivery target these presets serve.
