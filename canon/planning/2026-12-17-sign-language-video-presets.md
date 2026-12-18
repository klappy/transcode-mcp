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
