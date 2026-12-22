---
title: "Sign-Language Presets Round 2 — Corrected Scoring, Settings Re-Screen, and the x264 Macro Head-to-Head"
date: 2026-12-18
status: working
mode: handoff
derives_from: canon/handoffs/2026-12-18-sign-language-presets-session.md
complements:
  - canon/planning/2026-12-17-sign-language-video-presets.md
  - experiments/video-sign-settings/README.md
---

# Sign-Language Presets Round 2 — Corrected Scoring, Settings Re-Screen, and the x264 Macro Head-to-Head

> Second session on 2026-12-18. It found a scoring bug that depressed every VMAF number from the first session, re-ran the settings screen with corrected scoring, and started the macro head-to-head (resolution × frame rate × bitrate) on x264. The recommended candidate from the first session holds up.

## Corrections to the first session's record

1. **Frame pairing.** Matroska rounds timestamps to 1 ms, so libvmaf paired about one frame in three with the previous reference frame. Scores were about 16 points low on the signer (control 68.9 then, 84.77 corrected). The runner now pairs frames by index (`settb`, `setpts=N`, `trim=end_frame`). Do not quote absolute numbers from the first session's tables.
2. **The source is 50 fps.** Every sixth frame of the 60 fps upload is a duplicate, and the duplicate's position shifts at edit points. De-duplicated 50 fps references are built with `decimate=cycle=6`.
3. **Combination merge bug.** Later overrides reset preset, tune and ROI to the control. The first session's "veryslow" combinations ran at medium, and `tune=animation` was dropped. Fixed and tested.
4. **HEVC.** "About equal to x264" came from preset medium only. At preset slower, HEVC is clearly ahead (below).
5. **Review clip.** `daniel1_960x544_60fps_450k_signtuned.mp4` and its side-by-side were encoded with default AQ and keyint 250, not the candidate. They are not valid as labelled.

## Corrected settings screen

30 s of Daniel 1, 960×544, 60 fps, 450k, two-pass capped VBR (peak 2×, buffer 4×). 273 rows, 271 scored. Differences are VMAF versus plain preset medium (signer 84.77, signer p5 81.26, label 82.07). Run-to-run noise is about ±0.3. Raw rows: `experiments/video-sign-settings/results/2026-12-18-r2-screen-960x544-60fps-450k.jsonl`.

| Settings | Signer | Signer p5 | Label |
| --- | ---: | ---: | ---: |
| Candidate: aq-strength 0.2, qcomp 0.4, chroma-qp-offset 6, ref 0.2 s | +2.68 | +2.34 | +8.46 |
| Candidate + psy-rd 0.5:0.15 with chroma-qp-offset 7 | +3.20 | +2.98 | +9.09 |
| Candidate + preset slower | +3.16 | +2.89 | +9.04 |
| Candidate + preset veryslow | +3.36 | +3.04 | +8.35 |
| tune animation + veryslow + qcomp 0.4 + chroma-qp-offset 6 | +3.66 | +3.23 | +8.21 |
| Candidate + label ROI −6 QP, background +2 | +2.71 | +2.42 | +10.96 |
| HEVC Main10 medium (comparison) | +0.99 | −1.08 | +1.81 |
| HEVC Main10 slower (comparison) | +5.81 | +5.93 | +3.69 |
| AV1 SVT preset 6, 10-bit, one pass, no peak cap, 469 kbps (comparison) | +8.19 | +7.62 | +13.96 |

Hurts: aq-strength 1.5 (−3.0 signer), preset veryfast on the candidate (−2.7, −5.0 p5), trellis 0, 8x8dct 0, bframes 0, `area` scaler (−13.8 label), mbtree 0 (−13.2 label), qcomp 0.8 (−8.0 label). Signer ROI boosts of 3–10 QP leave the signer unchanged and drain the label.

## Conflicts and interactions

- `aq-mode=0` with mbtree on becomes `aq-mode=1` strength 0 (confirmed in the stream's settings string).
- FFmpeg drops `addroi` regions when `aq-mode=0`.
- psy-rd ≥ 0.25 lowers chroma-qp-offset by 2, psy-trellis by a further 1–2; pin the effective value when comparing psy settings.
- `ref` is clamped by the level's picture buffer (6 at 1616×912 Level 4.2).
- x265 documents `qcomp` 0.5–1.0. Two HEVC "sign-like" rows passed 0.4 and failed to open the encoder. The diagnosis is untested.

## Caveats

- One clip, one operating point. No corrected 2-minute confirmation yet.
- Encode times in the screen mix uncapped (first 100 rows) and 6-core-capped rows, and include lossless decode and scaling.
- VMAF is not trained on sign language. No signer review has been done.
- Only x264 rows record the encoder's effective settings. AV1's rate-control mode is inferred from the arguments.

## Macro head-to-head (in progress)

Plans: `experiments/video-sign-settings/head-to-head-x264-pair-bottom.json`, `-pair-middle.json`, `-pair-top.json`; runner `head-to-head-v2.mjs` (accepts per-lane cell lists and keeps every encode). The design is the operator's, given by voice on 2026-12-18:

- **Lanes.** The target bitrate is the locked variable. Each rung of a doubling ladder (128k to 4096k) is a lane, video only. Each lane finds the highest quality that holds its bitrate.
- **Two, two and two.** The six lanes are grouped in pairs. The bottom pair tests the lowest options, the middle pair the middle, the top pair the top, "and let there be some overlap". Above some size only the full frame rate is used. The cut points below are a reading of those words, not the operator's own numbers:

  | Pair | Lanes | Sizes | Frame rates |
  | --- | --- | --- | --- |
  | Bottom | 128k, 256k | 432×240, 576×320, 864×480, 960×544 | 25 |
  | Middle | 512k, 1024k | 960×544, 1280×720, 1616×912, 1920×1080 | 50, 25 |
  | Top | 2048k, 4096k | 1920×1080, 2560×1440, 3840×2160 | 50 |

  30 cells per setting, 90 encodes. Overlap at 960×544 and 1920×1080.
- **Priorities (operator).** Fingers and on-screen text: "See the fingers and the text. Those are our priorities." A lane winner needs both readable, not only a good overall score. The deliverable is one graph per lane with signer and label quality for each size and frame rate, plus still frames of hands and label from each winner, checked by eye.
- **Scores.** Primary: VMAF (Netflix, FFmpeg's built-in default model; version not pinned by the runner) on the signer box and on the 4× label crop; CAMBI (Netflix) for banding. Secondary, by operator request so that not everything rests on one measure: SSIM on the same regions, computed afterwards from the kept encodes. There is no separate hands region; the signer box stands in for it.
- **Settings.** The candidate from the first session runs first in every pair, then the control, then the round-2 refinement as an extra. H.264 only.
- **Sources.** Bottom pair: the 1616×912 lossless excerpt, views 1616×912 and 960×544. Middle and top pairs: a 3840×2160 lossless excerpt of the same 30 s (Daniel 1 master, SHA-256 `327be740…`, from 60 s, de-duplicated to 50 fps), views 1920×1080 + 960×544 and 3840×2160 + 1920×1080. Scores are comparable within a pair; across pairs only at a shared view, and the bottom pair's references were derived separately.
- **1080p is 1920×1088 (operator).** Every size lands on whole 16×16 macroblocks; 1080 does not, so the rung is encoded as 1920×1088 with sample aspect ratio 136:135, which displays at exactly 16:9 (the same ratio the 960×544 rung already carries). It is scored at the 1920×1080 view. The size tables above read 1920×1088 wherever they say 1920×1080.
- **Clip length (operator).** 30 seconds for the lane tests. All excerpts already were; nothing changed.
- **Queued for later (operator): low-bandwidth colour tricks.** At the bottom lanes, spend much less on colour and see whether fingers and text get clearer: stronger chroma-qp-offset than 6, and less chroma detail. Colour is reduced, never removed: no grayscale. Not part of the current run.
- **Level.** 3840×2160 at 50 fps needs H.264 Level 5.2, added to the policy for this cell; not every phone decodes it.

**Bottom pair, candidate settings, viewed at 960×544** (30 s, 25 fps, all within the rate gate; `results/2026-12-18-lanes-x264-candidate.json`, report built by `lane-report.py`). "Per-frame" is VMAF on the frames the encode has; the plain score frame-doubles against the 50 fps reference and so charges for dropped motion.

| Lane | Size | Fingers VMAF | per-frame | SSIM | Text VMAF | SSIM |
| --- | --- | --- | --- | --- | --- | --- |
| 128k | 432×240 | 50.9 | 69.8 | 0.951 | 14.9 | 0.811 |
| 128k | 576×320 | 52.5 | 71.4 | 0.954 | 41.6 | 0.873 |
| 128k | 864×480 | 51.2 | 69.0 | 0.953 | 72.1 | 0.946 |
| 128k | 960×544 | 49.7 | 66.7 | 0.951 | 76.6 | 0.973 |
| 256k | 432×240 | 58.7 | 82.2 | 0.966 | 15.4 | 0.812 |
| 256k | 576×320 | 61.4 | 85.4 | 0.971 | 42.1 | 0.880 |
| 256k | 864×480 | 62.6 | 86.6 | 0.973 | 80.2 | 0.960 |
| 256k | 960×544 | 62.5 | 86.2 | 0.973 | 89.9 | 0.986 |

Reading: the size barely moves the fingers score within a lane (about 3 points), but it decides the text: the label is unreadable at 240p and 320p and readable from 480p. Provisional picks by rule (best fingers among cells within 5 points of the best text): 864×480 at 128k, 960×544 at 256k. At 128k the stills show smeared fingers in fast motion at every size; that lane may not meet the fingers priority at all. To be confirmed by eye.

First middle-pair rows show the frame-doubled score costing 25 fps about 20 points against 50 fps at the same size and bitrate (960×544 at 512k: 75.6 at 50 fps, 55.7 at 25 fps), so the 50-versus-25 choice must be read with the per-frame score and by eye, not from the plain score alone.

**Middle and top pairs, candidate settings, viewed at 1920×1080.** Fingers and text are VMAF; "per-frame" as above.

| Lane | Size, fps | Fingers | per-frame | Text | Note |
| --- | --- | --- | --- | --- | --- |
| 512k | 960×544, 50 | 75.6 | 75.6 | 20.2 | |
| 512k | 960×544, 25 | 55.7 | 83.0 | 20.9 | |
| 512k | 1280×720, 50 | 76.0 | 76.0 | 50.6 | |
| 512k | 1280×720, 25 | 56.9 | 84.4 | 53.5 | |
| 512k | 1616×912, 50 | 73.6 | 73.6 | 68.4 | |
| 512k | 1616×912, 25 | 56.6 | 83.7 | 74.4 | |
| 512k | 1920×1088, 50 | 69.8 | 69.8 | 80.6 | 538.8 kbps, outside the rate gate |
| 512k | 1920×1088, 25 | 55.3 | 81.6 | 86.6 | rule pick |
| 1024k | 960×544, 50 | 85.5 | 85.5 | 21.3 | |
| 1024k | 960×544, 25 | 60.3 | 90.9 | 21.4 | |
| 1024k | 1280×720, 50 | 87.9 | 87.9 | 54.7 | |
| 1024k | 1280×720, 25 | 62.3 | 93.6 | 54.9 | |
| 1024k | 1616×912, 50 | 88.2 | 88.2 | 75.7 | |
| 1024k | 1616×912, 25 | 63.0 | 94.4 | 77.3 | |
| 1024k | 1920×1088, 50 | 87.3 | 87.3 | 89.0 | rule pick |
| 1024k | 1920×1088, 25 | 62.8 | 94.1 | 91.4 | |
| 2048k | 1920×1088, 50 | 95.1 | | 92.3 | rule pick |
| 2048k | 2560×1440, 50 | 94.4 | | 94.7 | |
| 2048k | 3840×2160, 50 | 90.8 | | 95.0 | |
| 4096k | 1920×1088, 50 | 98.3 | | 93.4 | rule pick |
| 4096k | 2560×1440, 50 | 98.2 | | 95.9 | |
| 4096k | 3840×2160, 50 | 97.3 | | 96.7 | |

Reading:

- The text score depends on the viewing size. A 960×544 encode's label scores 90 on a 960×544 view and 20 on a 1920×1080 view. Lane picks are therefore tied to the screen assumed; the bottom pair was read at 960×544, the others at 1920×1080.
- At 1024k and above, 1920×1088 at 50 fps holds fingers and text together; larger sizes add a little text and cost a little on fingers at a 1080p view. On a 3840×2160 view the order changes: text from a 1088p encode scores 39, from 2160p 92 to 95, with fingers within 4 points.
- 512k is the contested lane. 50 fps keeps motion but text is only readable at sizes where fingers drop to 70 to 74; 25 fps has sharper frames (per-frame 82 to 84) and better text, at the cost of motion. The rule picks 1920×1088 at 25 fps on text alone; that conflicts with the operator's smoothness concern and needs eyes.
- Half rate: per-frame fingers scores are 6 to 8 points above 50 fps at the same size and bitrate; frame-doubled scores are about 20 to 25 below.
- 3840×2160 at 50 fps (Level 5.2) encoded and decoded; encode wall time 54 to 68 s for 30 s at the 6-core cap, against 27 s for 1088p.

**Plot with samples (operator request).** `lane-plot.py` builds an interactive page from `results/2026-12-18-lanes-x264-candidate.json`: one panel per lane, x = resolution, y = VMAF, fingers and text series, solid for 50 fps and dashed for 25 fps, the rule's pick ringed. Each dot plays a sample of that cell's encode; two cells can be loaded side by side. The lanes file holds 30 cells for the candidate settings (8 bottom, 16 middle, 6 top), not 39. Samples are the first 10 s of each exact encode, cut by stream copy with no re-encode (each encode has a single keyframe, at the start, so a copy must start there); 39.1 MB in all. The videos are not in the repository: they are third-party footage and this repository is public, so the page and samples were put in a private artifact of the operator's, and a local copy is at `~/ISLV-YouTube/review/lane-plot-2026-12-18/`. Not verified: playback inside the hosted page (it needs the operator's sign-in), and whether a given phone decodes the 2560×1440 and 3840×2160 samples at 50 fps (H.264 Level 5.1 and 5.2).

**Dense round (operator: "we need more transcodes to really see the trend lines").** Candidate settings only, 72 new cells on top of the first 30, 102 in all. Plans: `head-to-head-x264-dense-{bottom,middle,top}.json`, which list only the new cells. The size list is the assistant's choice: every size a whole number of macroblocks near 16:9.

| Pair | Lanes | Sizes (heights) | Frame rates | New cells |
| --- | --- | --- | --- | --- |
| Bottom | 128k, 256k | 192, 240, 288, 320, 368, 400, 432, 480, 544, 608, 720 | 25 and, new, 50 | 36 |
| Middle | 512k, 1024k | 432, 480, 544, 608, 672, 720, 816, 912, 1008, 1088, 1264 | 50, 25 | 28 |
| Top | 2048k, 4096k | 912, 1008, 1088, 1264, 1440, 1808, 2160 | 50 | 8 |

50 fps in the bottom pair goes beyond the first round's reading of the operator's design; it is there to show the 50-versus-25 trend, not as a recommendation. Queued behind the control and tuned runs.

**512k showcase (operator: "intuition tells me that using extra frames makes things blurrier. I need to see those side by side").** `lane-showcase.py` builds a page for one lane: 25 against 50 fps at the same size (1280×720, 1616×912, 1920×1088) played in step, with slow motion and frame stepping, each cell's scores, and matched stills of the hands area beside the original. Still frames are the four highest-motion even frames of the first 10 s (30, 102, 170, 334), skipping a wipe transition near frame 284. The operator's intuition matches the per-frame score: at the same bitrate each 25 fps frame is sharper (per-frame fingers 82 to 84 against 70 to 76 at 50 fps); the whole-clip score favours 50 fps only because it charges 25 fps for the motion it drops. Private page; local copy at `~/ISLV-YouTube/review/showcase-512k-2026-12-18/`.

**Scoring split (operator's concern, relayed from the call: judge only the frames that are there).** Two scores per cell: "frames present" (VMAF against the matching source frames only; for 25 fps, every second 50 fps frame) and "with motion penalty" (the runner's frame-doubled score). They are identical at 50 fps. Both were already measured for all 30 candidate cells (`sign_pf`, `text_pf` in the lanes file); no re-encode or rescore was needed. The plot page now defaults to frames present, with a switch to the other. Picks under each, same rule:

| Lane | With motion penalty | Frames present |
| --- | --- | --- |
| 128k | 864×480, 25 | 864×480, 25 (fingers 69.0, text 72.3) |
| 256k | 960×544, 25 | 960×544, 25 (86.2, 90.1) |
| 512k | 1920×1088, 25 | 1920×1088, 25 (81.6, 86.8) |
| 1024k | 1920×1088, 50 | **1920×1088, 25** (94.1, 91.6) |
| 2048k | 1920×1088, 50 | 1920×1088, 50 (95.1, 92.3) |
| 4096k | 1920×1088, 50 | 1920×1088, 50 (98.3, 93.4) |

Only 1024k changes, from 50 to 25 fps. Caution: frames-present scoring can never favour 50 fps at equal bitrate, because it gives no credit for motion; where both rates were tested it picks 25 fps by construction. Whether 25 fps reads well for signing is a judgement for the eye, and the top pair has no 25 fps cells to compare. Making frames present the primary score rests on a relayed one-word answer from the call and should be confirmed by the operator.

**Blocking as a third line (operator, on the 512k showcase: "clearly there's a lot of macro blocking"; "that needs to be a third line we plot").** `lane-block.py` runs FFmpeg `blockdetect` (no reference) on each encode at its own size, per frame, averaged over the clip: whole frame, and the hands area cropped on 16-pixel boundaries. Unencoded baselines (whole / hands): 544p 2.54 / 1.55, 1080p 2.71 / 1.67, 2160p 3.13 / 1.93. The plot shows hands blocking as a multiple of the baseline at that size (interpolated by height), on an inverted right axis. Hands blocking, × original, candidate cells:

| Lane | Cells (height@fps: ×) |
| --- | --- |
| 128k | 240@25 1.35, 320@25 1.76, 480@25 1.73, 544@25 1.70 |
| 256k | 240@25 0.98, 320@25 1.22, 480@25 1.62, 544@25 1.72 |
| 512k | 544: 1.51/1.40 (50/25), 720: 1.52/1.51, 912: 1.57/1.52, 1088: 1.66/1.65 |
| 1024k | 544: 1.10/1.07, 720: 1.23/1.20, 912: 1.30/1.24, 1088: 1.40/1.35 |
| 2048k | 1088 1.19, 1440 1.24, 2160 1.43 |
| 4096k | 1088 1.14, 1440 1.09, 2160 1.38 |

Reading: blocking rises with size at a fixed bitrate and falls with bitrate, and 25 fps is slightly cleaner than 50 fps at every size; the measure is orderly, not noisy, on these 30 cells. The rule's picks at 128k, 256k and 512k are among the blockiest cells of their lanes, because the rule favours the size that keeps the label readable. Picks not changed: blocking is not yet part of the rule (operator's decision). Limits: measured at encode size, so it does not see how blocks look after upscaling to the screen; x264's deblocking filter was left at its default. For the dense round, run `lane-block.py` after `lane-report.py`.

**Blur as a fourth line (operator: "the lower resolution ones don't seem to have as much of the macro blocking... They're a little fuzzier"; "I need those four numbers plotted").** `lane-block.py` now also runs FFmpeg `blurdetect` (no reference) after scaling each encode to the lane's viewing size, whole frame and hands area. Baselines on the hands area: 6.58 at the 960×544 view, 7.56 at the 1920×1080 view. Hands blur, × original:

| Lane | Cells (height@fps: ×) |
| --- | --- |
| 128k | 240 1.09, 320 1.14, 480 1.18, 544 1.19 |
| 256k | 240 1.04, 320 1.07, 480 1.10, 544 1.11 |
| 512k | 544: 1.11/1.08 (50/25), 720: 1.16/1.12, 912: 1.18/1.14, 1088: 1.19/1.14 |
| 1024k | 544: 1.04/1.02, 720: 1.07/1.05, 912: 1.09/1.06, 1088: 1.10/1.07 |
| 2048k | 1088 1.05, 1440 1.05, 2160 1.06 |
| 4096k | all 1.02 |

**Finding: this measure does not see the fuzziness the operator saw.** It ranks the smaller sizes as *sharper* on the hands at every bitrate; it is tracking the smoothing from starved bits, which grows with picture size, not the loss of fine detail from fewer pixels. A second attempt, Sobel edge energy on the hands area relative to the original, gave the same ordering (small sizes at 102 to 109% of the original, 1088p at 95 to 98%), probably because the hands area has little fine detail and the scaler adds edge contrast; that script was not kept. The score that does fall with size is text VMAF on the label. A proper resolution-loss measure for the hands is an open item. Blur is plotted as asked, on the same inverted right axis as blocking. No pick changes. The first chain (candidate, control, tuned; 90 cells) finished at 21:14 EST and its results files are refreshed in `experiments/video-sign-settings/results/`; the dense round is running.

**Recast picks: floors plus a combined score (operator: "Can we recast our picks based on those new averages?"; "we may need to pick priorities and thresholds. And discard anything below certain bands. But make sure half frame rate isn't scored on missing frames"; "Or scored with missing frames as a lower priority weighted item in the average. Hands, text, blocks, sharpness as our priorities or a different order?").** Fingers and text are scored on frames present. Combined score = weighted average, weights fingers 40, text 25, blocking 15, blur 10, fingers with motion penalty 10; blocking and blur enter as 100 − (× original − 1) × 100. Three floor sets offered, none locked (fingers ≥ / text ≥ / blocking ≤ / blur ≤): strict 85 / 80 / 1.4× / 1.10×; middle 80 / 70 / 1.6× / 1.15×; lenient 65 / 50 / 1.8× / 1.20×. All weights and floors are the agent's proposals. Winners among survivors, 30 candidate cells:

| Lane | Earlier pick | Strict | Middle | Lenient | No floors |
| --- | --- | --- | --- | --- | --- |
| 128k | 480p25 | nothing survives | nothing survives | 544p25 (of 2) | 544p25 |
| 256k | 544p25 | nothing survives | nothing survives | 544p25 (of 2) | 544p25 |
| 512k | 1088p25 | nothing survives | 912p25 (only survivor) | 1088p25 (of 5) | 1088p25 |
| 1024k | 1088p25 | 1088p25 (only survivor) | 1088p25 (of 4) | 1088p25 (of 6) | 1088p25 |
| 2048k | 1088p50 | 1088p50 (of 2) | 1088p50 (of 3) | 1088p50 | 1088p50 |
| 4096k | 1088p50 | 1440p50 (of 3) | 1440p50 | 1440p50 | 1440p50 |

Sensitivity: swapping the text and blocking weights (text 15, blocking 25) flips 256k lenient to 480p25, 512k lenient to 912p25, and 1024k middle and lenient to 912p25. Fingers 50 / motion 5 flips 512k lenient to 912p25. Fingers 30 / text 30 / motion 15 flips nothing. So 512k (912p against 1088p) and 1024k are decided by how much blocking matters against label readability; the bottom two and top two lanes are stable. At 128k and 256k the binding limit is blocking (1.6 to 1.76× at the sizes where the label is readable) and, at 128k, fingers (67 to 71). The plot page has a Combined option and a floors selector that greys discarded cells.

**Split view (operator: "Can we have a Split View 50/50 on the AB viewing test?").** `split-view.js`, shared by both page builders: the two clips are stacked on one 16:9 frame at the same display size, A left of a draggable divider and B right of it, played in step, with pause, half and quarter speed, frame stepping, restart and a 50/50 reset. On the plot page it compares the loaded A and B; on the 512k showcase each size has a "Split view 25 | 50" button. Side by side stays available.

**Zoom in the split view (operator: "I just need a way to zoom and pixel peep during").** The split view now zooms 1× to 16×: wheel or trackpad, two-finger pinch, drag to pan, buttons for 1×, 2×, 4×, 8× and "Hands". Both clips share one zoom and position, the divider is dragged by its handle, and pixels are shown unsmoothed when zoomed (`image-rendering: pixelated`). On the plot page it opens with one clip loaded (zoom only) or two (compare). Checked on desktop and phone-width viewports with wheel, drag and buttons; pinch and iPhone Safari's handling of unsmoothed video are untested.

**Settings comparison, first run complete (90 cells: 30 sizes/rates × candidate, control, tuned extra; 0 failed).** Mean over each lane's cells; fingers / text are VMAF with motion penalty (bottom pair at the 960×544 view, others at 1920×1080).

| Lane | Cells | Control (plain medium) | Candidate (canon) | Tuned extra (not canon) |
| --- | --- | --- | --- | --- |
| 128k | 4 | 46.7 / 42.9 | 51.1 / 51.3 | 52.9 / 52.5 |
| 256k | 4 | 59.2 / 52.2 | 61.3 / 56.9 | 62.2 / 57.2 |
| 512k | 8 | 60.0 / 48.6 | 64.9 / 56.9 | 66.7 / 58.1 |
| 1024k | 8 | 72.3 / 56.8 | 74.7 / 60.7 | 75.6 / 61.2 |
| 2048k | 3 | 90.9 / 89.5 | 93.4 / 94.0 | 94.3 / 94.3 |
| 4096k | 3 | 97.0 / 93.3 | 97.9 / 95.3 | 98.2 / 95.5 |

Ranking by value: (1) candidate over control is the large step, +1 to +5 fingers and +2 to +8 text in every lane at the same encode time (24.6 s against 24.3 s mean wall per cell at 6 threads); the gain is largest at 128k and 512k and shrinks as bitrate rises. (2) Tuned extra over candidate adds +0.3 to +1.8 fingers and +0.2 to +1.2 text for about 11% more encode time (27.3 s); consistent in sign across all six lanes but small. Rate gate: control missed in 2 cells, candidate in 1 (512k 1088p50), tuned in none. These are means across sizes within a lane, single clip, 30 s; not yet rescored on frames present, blocking or blur.

**Dense round complete (72 new candidate cells, 0 failed; 102 on the plot).** Finished 22:58 EST; scored with VMAF both ways, SSIM, blocking and blur; samples for every cell on the plot page. Rate-gate misses at 128k: 320p50, 368p50, 400p50, 432p50, 480p50, 544p50, 608p25, 608p50, 720p25 at 128k; 608p50 and 720p50 at 256k; 1088p50 and 1264p50 at 512k. So 128k cannot hold 50 fps above 288p, nor 25 fps above 544p. Combined-score winners (weights 40/25/15/10/10) with survivors in brackets:

| Lane | Strict | Middle | Lenient | No floors | If blocking outweighs text |
| --- | --- | --- | --- | --- | --- |
| 128k | none | none | 544p25 (4) | 544p25 | 432p25 (lenient) |
| 256k | none | 432p25 (1) | 544p25 (12) | 544p25 | 400p25 (lenient) |
| 512k | none | 912p25 (1) | 1088p25 (10) | 1088p25 | 912p25 |
| 1024k | 1088p25 (5) | 1088p25 (8) | 1088p25 (12) | 1088p25 | 1008p25 |
| 2048k | 1264p50 (5) | 1264p50 (7) | 1264p50 (7) | 1264p50 | 1008p50 |
| 4096k | 1264p50 (6) | 1264p50 (7) | 1264p50 (7) | 1264p50 | 1008p50 |

Trend reading: near each winner the combined score is nearly flat (128k: 544p 63.4, 432p 63.4, 480p 63.0; 512k: 1088p 73.7, 912p 73.6, 1008p 73.5; 1024k: 1088p 85.9, 1008p 85.8, 1264p 85.3; 2048k: 1264p 92.9, 1008p 92.8, 1088p 92.3), so neighbouring sizes are ties on one 30 s clip and the choice between them is set by the text-against-blocking priority, not by measurement. Fingers (frames present) peak at smaller sizes than text does in every lane; text keeps rising with size until the rate gate. New at the top: 1264p beats both 1088p and 1440p at 2048k and 4096k. At 50 fps the bottom lanes score well below 25 fps on frames present, as expected.

**Plot page redesigned (operator, 2026-12-19: "Yes, redesign the page").** The template moved out of `lane-plot.py` into `lane-plot.html`. The page now reads as the decision, phone first: (1) the two choices, floors (none, lenient, middle, strict) and what ranks after fingers (readable label or blocks and banding), which recompute everything in the page; (2) a pick card per lane with the winner, its four numbers, how many cells pass, the next best and its margin, and Play / Compare with next (opens the split view with zoom) / Chart; (3) one lane chart at a time with lane tabs, line toggles and thinned size labels, plus a table of every cell with the floor it fails; a bottom dock holds A and B and the split view. It opens on lenient floors with label first, as a starting view and not a decision. Checked locally at 375 px and desktop width.

**Priorities and thresholds set on the page (operator, 2026-12-19: "I want a clear and easy way to arrange my priorities and thresholds. With that the new winners should emerge and be showcased.").** The first section of the plot page is now a five-row priority list (fingers, text, blocking, blur, motion) reordered with up and down buttons, with weights by position 40, 25, 15, 10, 10, and four threshold sliders (fingers at least, text at least, blocking at most, blur at most) with None / Lenient / Middle / Strict presets. Winners per lane recompute as they change; a "Your settings" line states the current order and thresholds in words so they can be read back for the record. Settings are not saved between visits. The operator's chosen order and thresholds are still to be recorded here once given.

**Thresholds all run the same way (operator, 2026-12-19: "as I move blocking, it does the opposite... you can't raise the bar moving left").** On the page, blocking and blur are now shown as higher-is-better scores from 0 to 100: blocks and banding = 100 − (blocking × original − 1) × 100, sharpness = 100 − (blur × original − 1) × 100, the same mapping the combined score already used. All four sliders are "at least", and moving right always drops more encodes. Presets in the new scale (fingers / text / blocks and banding / sharpness): lenient 65 / 50 / 20 / 80, middle 80 / 70 / 40 / 85, strict 85 / 80 / 60 / 90, which are the earlier 1.8×, 1.6×, 1.4× and 1.20×, 1.15×, 1.10× limits. Cards, table, chart and the settings line use the same names; the chart's second axis is gone. The stored data keeps the raw × original values.

**Crops that explain each number (operator, 2026-12-19: "make every hero number explain itself with a pixel-peep crop ... each beside the matching source crop").** New `lane-crops.py`. For each of the 102 cells it takes per-frame scores on every 10th source frame (150 frames): region VMAF for the signer box and the label at view size, blockdetect on the hands at the encode's own size, blurdetect on the hands at view size. For each score the crop shown is the sampled frame nearest that cell's median, skipping frames where a skin-colour search finds no hands. The hands window is 20% of the frame width, 4:3, placed by that search on the original. Fingers and sharpness crops are the encode scaled to view size as scored; the blocks-and-banding crop is the encode's own pixels enlarged with nearest neighbour; the text crop is the label box. One sheet image per cell (8 tiles), kept out of the repo with the samples. Ran at 6 jobs, one thread each, nice 19. Limits: per-frame scores are on a 1-in-10 sample, so "typical" is the median of the sample; the hands window sometimes includes the chin; sheets are JPEG, so they add slight compression of their own. The page also gained a "Start here" list of five steps at the top.

**Who beats the winner, and what raising a bar costs (operator, 2026-12-19: "Can you tell me how many of them got a better score than what this winner got on the fingers? ... if I do that, then I can actually see ... it makes the other things worse").** Under each score on a winner card the page now says how many encodes in that lane score higher on that one measure, the best such score, and how many of those pass the thresholds as set. A button raises that threshold to one point above the winner's score. Once any setting differs from the starting point, a bar at the top of the winners says what changed, each card shows the earlier winner and the difference on all four scores, and Undo restores the starting point; "Keep these" makes the current settings the new starting point. Thresholds apply to every lane, so raising one for a lane can leave another lane with nothing passing; the cards show that.

**Thresholds per bitrate (operator, 2026-12-19: "each bit rate needs its own temporary threshold overrides").** The sliders in the rules section are now the general thresholds. Each lane card can hold its own values for any of the four: the raise-the-bar buttons set them for that lane only, and a "Thresholds for this bitrate only" panel on the card has four sliders. A card with its own values says so ("Only for 512k: fingers ≥ 82 (general 65)") and has a reset; the rules section has a remove-all. The "Your settings" line lists them. Undo and the trade-off deltas cover them too. Also recorded the same day: the YouTube master for Daniel 1 is format 315, 3840×2160 VP9 at 60 fps and about 7.3 Mbps; a half-size round trip of the signer box loses little at 2160 (48.6 dB luma PSNR) against 42.7 dB at 1080, so it carries little detail above 1080p.

**Source survey (operator, 2026-12-19: "see if there's a way for us to find a video that seems cleaner than the one we're using").** New `source-survey.py`, run on the 51 masters already on the machine (13 Daniel, 37 New Testament, 1 dictionary); nothing new was downloaded. Per video: 9 frames over 16 s from the middle, signer box, luma PSNR of a half-size round trip at native size and from a 1080-high copy, blockdetect and blurdetect. Results: `experiments/video-sign-settings/results/2026-12-19-source-survey.tsv`. 48 of 51 are 3840×2160 at 60 fps (37 VP9 at 4.8 to 14 Mbps, 11 AV1 at 3.7 to 6.2 Mbps); 3 are 1080p only. Standard verse-layout videos cluster at 48 to 54 dB for the native round trip (Daniel 1: 50.0), so none carries much detail above 1080p. Outliers are different layouts, checked by eye on one frame each: the two book introductions (32.4 and 38.7 dB) and Revelation 19 (43.3) have rendered text inside the box, and the dictionary entry (45.8, 14 Mbps) has a painted background. The rendered text is crisp at 1:1, so the edit is a real 4K composite; the signer footage is the soft part. Lowest among standard-layout videos: Revelation 7 (44.9 dB, 11.1 Mbps), Acts 1 (47.3), Daniel 2 (47.9). Daniel 1 has the lowest blockdetect value of the verse videos (1.725). Limits: 9 frames from one window per video; the round-trip figure also moves with motion and framing, so differences of a point or two are not meaningful; cause of the softness (camera, keying, YouTube encode) not established.

### 2026-12-19: Revelation 7 as a second source clip; three-view plot page

Asked for in the user's words: "Try Revelation 7", then "We plot and chart everything again. Averages of the two video, or toggle between them."

- Clip: `Revelation_Chapter_7` master (3840x2160 VP9 60 fps, 11.1 Mbps), 30 s from 1:00, de-duplicated to 50 fps with `decimate=cycle=6` exactly as Daniel 1.
- Run: the same six lane plans, x264 candidate settings only, 102 encodes, 128k to 4096k at 25 and 50 fps, six cores at nice 19. 102 ok, 0 failed. Encoding 09:58 to 12:52 EST, scoring to 14:22.
- Results: `results/2026-12-19-h2h-x264-{pair,dense}-{bottom,middle,top}-rev7.jsonl`, lanes in `results/2026-12-19-lanes-x264-candidate-rev7.json`, page config in `results/2026-12-19-lane-plot-clips.json`.
- This clip's own unencoded baselines (hands area): blockdetect 1.733 / 1.928 / 2.227 at 544p / 1080p / 2160p (Daniel 1: 1.551 / 1.674 / 1.926); blurdetect 6.597 / 7.664 at the 960 and 1920 views (Daniel 1: 6.583 / 7.557). Blocks-and-banding and sharpness scores are relative to each clip's own baseline.
- Page: `lane-plot.py --clips` builds three views, "Average of both" (same encode's scores averaged; within-rate only if within rate on both clips), "Daniel 1", "Revelation 7". Winners, hero numbers, charts, table and per-bitrate thresholds follow the selected view. In the average view the sample and crops shown are Revelation 7's.

Winners with the default rules (lenient thresholds, order fingers, text, blocks and banding, sharpness, motion):

| Bitrate | Daniel 1 | Revelation 7 | Average of both |
|---|---|---|---|
| 128k | 544p25 | 400p25 | 432p25 |
| 256k | 544p25 | 432p25 | 432p25 |
| 512k | 1088p25 | 1088p25 | 1088p25 |
| 1024k | 1088p25 | 1264p25 | 1008p25 |
| 2048k | 1264p50 | 1264p50 | 1264p50 |
| 4096k | 1264p50 | 1440p50 | 1264p50 |

Reading: the clips agree outright at 512k and 2048k. Where they differ the margins are small: the runner-up is within 0.5 points of the winner's combined score in most lanes (for example 1024k average: 1008p25 85.7 vs 1088p25 85.7; 512k Revelation 7: 1088p25 75.1 vs 1264p25 75.1). The one real shift is at 128k and 256k, where Revelation 7 prefers a smaller frame than Daniel 1 (400p to 432p instead of 544p). At 128k only 2 of 22 Revelation 7 encodes pass the lenient thresholds against 4 for Daniel 1, and its label score is lower (59 vs 77 for the winners).

Checked on a local copy: three views switch, 0 broken images, no console errors, 375 px wide with no sideways scroll, a Revelation 7 sample plays, a 128k-only threshold override changed 128k (4 to 1 passing) and left 256k alone. Not checked: the hosted page (needs the owner's sign-in), iPhone Safari.

Next source named by the user: "Dictionary clip will be the third follow up." Not started.

### 2026-12-19: "Clean hands" renamed "Blocks and banding in shirt and background"

The user asked for the rename on a call (relayed; his reason: the score measures macroblocking and banding, not what the hands look like). Renamed everywhere on the plot page and in this journal; "Blocks and banding" where space is tight. Nothing else changed: same score, 100 - (blockdetect ratio to the original - 1) x 100.

Open point for the name: the score is FFmpeg blockdetect on the window around the hands, so today it measures block edges there, not banding and not the shirt or background specifically. Whether to move the measured area to shirt and background is the user's call.

### 2026-12-19, evening: blocks and banding rescored on shirt and bottom-right; 64k and 96k lanes; legend

Klappy's words that drove this round: "User doesn't notice it in the hands... it's changing the banding on the background or on the shirt." "So yeah, let's do the shirt. In the bottom right. The bottom right is kind of like this gradient on the screen... on the 128, bit, if you look at the highest resolutions, it looks absolutely terrible in that banding." "Well, let's go half of the 128. Let's go to an extreme." "we need to take a look at the in between of 96." "Let's not worry about the extra frame rates" (for the two new lanes). "We just need to make sure every chart or plotted chart has a legend." "make everything 0 to 1 or 0 to 100 and make 1 or 100 good."

What changed:

- **Blocks and banding is now a full-reference measure of two patches**, every frame of the scored 30 s, against the unencoded original at view size: the shirt (x 0.42 to 0.58, y 0.82 to 1) and the bottom-right background (x 0.8 to 1, y 0.6 to 1). Score = luma PSNR of the two patches' mean error, mapped 0 at 25 dB to 100 at 50 dB, higher is better. Script: `lane-flat.py`. Raw shirt and bottom-right dB are shown in the table. Whole-frame PSNR and CAMBI are stored in the lanes files but not scored (CAMBI reads under 0.6 everywhere and does not separate these encodes). The old hands-window blockdetect ratio stays in the data as `block_x`.
- **Why not blockdetect on the background:** it swings from 3 to over 3000 on a flat area. Unusable.
- **A flaw caught before it reached the page:** Daniel 1's shirt read a flat 28 dB at every size and bitrate. Cause: the Daniel 1 files run half a second past the scored 30 s and do not match the reference there (frames 755 onward read 13 to 16 dB). The measure is now trimmed to the scored 30 s; the same encode reads 44 dB. Cache key bumped to v3 so no v1 or v2 number is used.
- **64k and 96k lanes** on both clips, 25 fps only, ten sizes 144p to 544p, candidate settings unchanged (`head-to-head-x264-floor.json`). 40 encodes, 0 failed.
- **Page:** legend under the chart (score colours, 50 fps solid, 25 fps dashed, winner ring, faded = below threshold, and "0 to 100, top is best"); crop tile for blocks and banding now shows the shirt and the bottom-right corner with the measured area outlined; explainer says why the line falls as size grows (same bits over more pixels, so flat areas block up; it is not inverted).

Results with the default rules (fingers at least 65, text at least 50; order fingers, text, blocks and banding, sharpness, motion):

| Bitrate | Daniel 1 | Revelation 7 | Average of both |
|---|---|---|---|
| 64k | nothing passes | nothing passes | nothing passes |
| 96k | nothing passes | nothing passes | nothing passes |
| 128k | 480p25 | 400p25 | 432p25 |
| 256k | 544p25 | 544p25 | 544p25 |
| 512k | 1088p25 | 1088p25 | 1088p25 |
| 1024k | 1088p25 | 1088p25 | 1088p25 |
| 2048k | 1264p50 | 1088p50 | 1264p50 |
| 4096k | 1440p50 | 1440p50 | 1440p50 |

Changes from the old hands-window score: Daniel 1 128k 544p to 480p; Revelation 7 256k 432p to 544p, 1024k 1264p to 1088p, 2048k 1264p50 to 1088p50 (a tie, 93.3 each); Daniel 1 4096k 1264p to 1440p. The two clips now agree at 256k, 512k, 1024k and 4096k. Most runner-up gaps are under one point.

64k against 96k against 128k (average of both clips, best 25 fps sizes):

| Lane | Best fingers | Text at that size | Best balanced size | Fingers / text / blocks and banding there |
|---|---|---|---|---|
| 64k | 49 at 240p | 11 | none usable | at 432p: 38 / 53 / 32 |
| 96k | 62 at 240p to 320p | 11 to 37 | 400p | 60 / 57 / 46 |
| 128k | 70 at 288p to 400p | 26 to 60 | 432p | 69 / 67 / 51 |

96k misses the fingers bar of 65 by 3 to 5 points and is far closer to 128k than to 64k. 64k is well short on fingers everywhere and x264 overshoots the 64k target at 240p and above. Bottom-right raw dB falls steadily with size in every low lane, as Klappy saw by eye.

Checked on the local copy in a browser: three views, all eight lanes, legend text, table columns, 0 broken images, no console errors, 375 px width with no sideways scroll, a 64k sample plays. Not checked: the hosted page (needs Klappy's sign-in), iPhone Safari.

### 2026-12-19, late: library size estimate per bitrate

Klappy: "Let's calculate on that page an estimate the total file size of each bitrate for the NT, OT, Full Bible, Dictionary, Total."

New `content-durations.py` totals running time from the inventory of the public ISLV YouTube channel taken 2026-12-17 (4,201 videos: id, seconds, title; nothing downloaded to count it), sorted by title. Output `results/2026-12-19-content-durations.json`; `lane-plot.py --durations` puts it on the page as a new section with the sizes, the running times and every assumption.

| Part | Videos | Hours | Basis |
|---|---|---|---|
| New Testament | 289 | 49.5 | measured |
| Old Testament on the channel | 782 | 105.7 | measured |
| Old Testament missing (Numbers 2 to 36, Deuteronomy, Isaiah, Jeremiah 3 to 52) | | 27.6 | estimated: 4,793 verses at the measured 20.73 s per verse |
| Old Testament complete | | 133.3 | estimated |
| Full Bible | | 182.7 | estimated |
| Dictionary | 3,052 | 35.6 | measured |
| Total | | 218.3 | estimated |

Size in GB (bitrate x running time, video only, 1 GB = 1,000 MB):

| Bitrate | NT | OT | Full Bible | Dictionary | Total |
|---|---|---|---|---|---|
| 64k | 1.4 | 3.8 | 5.3 | 1.0 | 6.3 |
| 96k | 2.1 | 5.8 | 7.9 | 1.5 | 9.4 |
| 128k | 2.8 | 7.7 | 10.5 | 2.0 | 12.6 |
| 256k | 5.7 | 15.4 | 21.0 | 4.1 | 25.1 |
| 512k | 11.4 | 30.7 | 42.1 | 8.2 | 50.3 |
| 1024k | 22.8 | 61.4 | 84.2 | 16.4 | 101 |
| 2048k | 45.6 | 123 | 168 | 32.8 | 201 |
| 4096k | 91.2 | 246 | 337 | 65.5 | 402 |

Assumptions: OT, Full Bible and Total are estimates because four books are not fully on the channel; verse counts are the standard Protestant ones (OT 23,145); real files run 2 to 5 percent larger (measured overshoot plus wrapper); no audio; 50 story videos (6.9 h) and 28 other videos (6.0 h) are not counted; running times are from the YouTube copies, not the masters; shipping several bitrates means adding rows. Checked locally at 375 px: both tables fit, no console errors.

### 2026-12-20 (UTC), late evening Eastern on the 19th: 16k and 32k lanes; masked-signer test set up

Operator: "Can we run extreme tests down to 16/32kbps?" Plan `head-to-head-x264-extreme.json`: 16k and 32k, 25 fps, seven sizes from 192x112 to 656x368, candidate settings unchanged, both clips, six cores at nice 19. 28 encodes, 0 failed. Results in `results/2026-12-20-h2h-x264-extreme-{rev7,dan}.jsonl`.

- 16k: unusable. Average of both clips, fingers 0 to 4 and text 1 at every size. x264 cannot hold the target either: 17 to 19 kbps delivered.
- 32k: nothing passes. Fingers peak at 25 (336x192), where the verse label is unreadable (text 1); text peaks at 14 (512x288), where fingers are 18. Delivered 35 to 37 kbps at every size but 656x368 (32 kbps, fingers 7).
- Library size at these rates (same durations as before): 16k 1.6 GB total, 32k 3.1 GB total.

Page: ten lanes. The artifact holds at most 512 files, so `lane-plot.py` now stacks the two clips' crop sheets into one file per cell (`crops/pair-*.jpg`); the lane with no encode inside its bitrate gate no longer breaks the "closest" line.

Operator, on the masked-signer idea: "Let's focus on cropping and super imposing a masked version of the video over a static background. Can you run that separate test?", then "Focus on our best findings", "First figure out what our cropping gives us. Do we save half of our pixels using the crop? ...", and on the wipe transitions "But that comes later."

Crop measurement (every 5th frame of both 30 s clips at 320x180, verse-change wipe excluded): the signer and hands span x 11.3 to 85.0 percent of the width and reach within 3 to 6 percent of the top; the shirt runs to the bottom edge. The tightest fixed crop is therefore about 74 percent of the width at full height: about 30 percent of the pixels saved, not half. Half the time the signer sits within 27 to 68 percent of the width. Daniel 1 has a full-width wipe from 5.4 to 6.5 s; Revelation 7 has none in its 30 s. No fix built.

Test queued after the 16k and 32k scoring (assistant's design): `mask-plate.py` builds a clean background plate (per-pixel median of background pixels), `mask-source.sh` replaces the background with it (signer mask = difference from the plate, dilated and feathered; 40-frame check: signer about 50 dB against the original, shirt untouched). Arm 1 `head-to-head-x264-mask.json`: clean background, full frame. Arm 2 `head-to-head-x264-maskcrop.json`: the strip x 160 to 1392 of 1616 at the same heights, put back over the plate with the original label by `mask-crop.py` and scored as a composite. Lanes 16k to 128k at 25 fps, four sizes per lane from where plain fingers peak up to one step above the plain winner, both clips, 80 encodes. Results to follow.

### 2026-12-20 (UTC): second view of the same data, by picture size

Operator: "We may need to pivot our data from all the tests we ran... we can focus on resolution and chart/plot all the bitrates for that resolution. Does that make sense? Two views of the same data. That helps humans see which to choose." Page section "One picture size across all bitrates": pick a size, the chart runs bitrate across and the same four scores up, with its own legend, a count of the lanes that size was tested in, and reference screen heights. No new encodes. Caveat drawn on the chart: lanes up to 256k are scored at a 960x544 view and lanes from 512k at 1920x1080, so a size's scores step down across that line. Held on the operator's word ("Wait on those"): 2560k and 3072k lanes. Pass bar for the masked-signer test, operator: "crop test must save us 50% file sizes or double our effective resolution class", confirmed as one lane up.

### 2026-12-20 (UTC): device-size fill queued

Operator: "What encodes do we need to run to make sure each resolution finds its optimal bitrate?", "Think go beyond the ends of the current plot lines of the short ones to ensure we see the curves and select based on data.", and, offered six device sizes (74 encodes) or every size (182), "Six device sizes". Plan `head-to-head-x264-device.json`: 720p, 816p, 912p, 1088p, 1264p, 1440p; for each, the missing bitrates, one lane below where its line starts and lanes above until two are past where it looks flat (64k to 8192k; 8192k is a ceiling check only). Encoded from the 2160p excerpt and scored at one 1920x1080 view so a size reads as one curve. 41 encodes per clip, 82 in all: the 74 offered plus 720p at 128k and 256k re-encoded for the 1080p-view score (assistant's addition; the earlier ones were scored at 960x544 only). Queued behind the masked-signer run, six cores at nice 19. Also on the page since the last entry: the two views are tabs, "By bitrate" and "By picture size".

### 2026-12-20 (UTC): lower bitrate as a score on the picture-size tab

Operator: "On the resolution pivot… we need to account for file size, as it is important factor i don't think we account for in selection, right?" then "Nah, just create a new priority of lower bitrate as a score on the resolution tab." A library-size axis with card limits was built first (commit b55c2b0) and replaced by this. Lower-bitrate score: 100 at the lowest lane, 0 at the highest, linear in doublings of the delivered bitrate (12.5 points a doubling over 16k to 4096k; the scale will stretch when the 8192k lane lands). Best value = (100 - w)% Combined quality score + w% lower-bitrate score, among encodes passing the thresholds; w is 25 by default, with Off, 10, 25, 40 on the page. The formula and default weight are the assistant's choices. By-bitrate winners are not affected. Existing data only.

### 2026-12-20 (UTC): masked-signer test result: fails the bar

Bar (operator): "crop test must save us 50% file sizes or double our effective resolution class", one lane up. 80 encodes, both clips, 16k to 128k, four sizes a lane, 25 fps, scored at 960x544 on the frames present. Results in `results/2026-12-20-lanes-mask-{bg,crop}-{rev7,dan}.json`.

- Clean background (signer over a noise-free still plate, full frame): fingers within 0.7 points of plain in every one of the 20 cells (average of both clips), text within 2. No gain.
- Strip (crop to 74% of the width, composite back over the plate): fingers 0 to 1.7 points below plain in every cell. No gain. Its text score (31.7 in every cell) is not a measurement of the encode: the strip's right edge cuts through the verse label, so the composite shows half the label. A bug in the test's compositing, not fixed, since the arm fails on fingers anyway.
- Against the bar at 64k: plain best fingers 49; plain needs 96k for 62 and 128k for 70. Masked at 64k gives 49 and 48. Short by 13 points for one lane up, and there is no bitrate saving at all.
- Why (assistant's reading, not measured separately): the background in these clips is already still, so x264 spends almost nothing on it; the bits go to the signer either way.
- By eye, one frame at 128k 432p (Revelation 7): no visible seam or colour step where the strip meets the plate; the label is cut as noted.
- Wipe transition in Daniel 1 was not excluded from scoring. No page section was built for this test.

### 2026-12-20 (UTC): device-size fill results

82 encodes, 41 a clip, all inside the plan; 0 failed. Finished 04:31 EST (about 3 h 25 min at six cores, nice 19). Scores for every encode at 432p and up are now also measured at one 1920x1080 view: `results/2026-12-20-lanes-size-{rev7,dan}.json`, raw rows in `results/2026-12-20-h2h-x264-device-{rev7,dan}.jsonl`. The By picture size tab reads these; the By bitrate tab is unchanged.

Fingers / text, frames present, average of both clips, 1080p view:

| Size | 256k@25 | 512k@25 | 1M@25 | 2M@25 | 2M@50 | 4M@25 | 4M@50 | 8M@25 | 8M@50 |
|---|---|---|---|---|---|---|---|---|---|
| 720p | 65/49 | 84/53 | 93/54 | 98/55 | 93/55 | 99/55 | 96/55 | | |
| 816p | 63/58 | 83/65 | 94/67 | 98/68 | 94/67 | 99/68 | 97/68 | | |
| 912p | 60/64 | 83/74 | 94/77 | 98/78 | 95/78 | 100/79 | 98/78 | 100/79 | 99/79 |
| 1088p | 52/72 | 80/87 | 94/91 | 99/93 | 95/92 | 100/94 | 98/93 | 100/94 | 99/94 |
| 1264p | 44/68 | 77/87 | 93/93 | 99/94 | 94/93 | 100/95 | 98/95 | 100/95 | 99/95 |
| 1440p | | 73/88 | 92/94 | 98/95 | 94/94 | 100/96 | 98/96 | 100/96 | 99/96 |

Readings (assistant's):
- Every size flattens by 2M at 25 fps (fingers 98 to 99) and by 4M at 50 fps (96 to 98). 8M adds at most 1 point anywhere: the ceiling check says nothing above 4M is worth shipping.
- Text is capped by picture size, not bitrate, once past 512k: about 55 at 720p, 68 at 816p, 78 at 912p, 93 at 1088p, 95 at 1264p, 96 at 1440p. So text needs 1088p; going past 1088p buys 2 to 3 points.
- 25 fps beats 50 fps on fingers at every size up to 2M, by 4 to 7 points at 1M and 2M. (Frames-present scores do not charge 25 fps for the motion it drops.)
- Best value at the page default (75% quality, 25% lower bitrate): 720p and 816p 1M@25; 912p, 1088p, 1264p 2M@50; 1440p 2M@25. At 40% lower bitrate: 720p, 816p, 912p 512k@25; 1088p, 1264p, 1440p 1M@25. At 10%: 4M@50 everywhere. The pick moves with the weight; the weight is the operator's to set.
- The lower-bitrate scale on the tab now runs 64k (100) to 8192k (0), 14.3 points a doubling.

Hosting: one version of the artifact may hold 256 MiB. Samples at 2M are now the first 5 seconds, at 4M 3 seconds, at 8M 2 seconds (still stream copies of the exact encode); below 2M they stay 10 seconds. The new encodes have no pixel-peep crop sheets (file-count limit 512; now 483).

### 2026-12-20 (UTC): wrap-up

Operator: "We're close enough buddy to focus on wrapping up." No new encode lanes. Nothing is running on the Mini.

Where it ended (x264, candidate settings, video only, two 30-second clips, average of both):
- Streaming, by bitrate (winner per lane under the default thresholds): 16k, 32k, 64k, 96k none passes; 128k 432p25; 256k 544p25; 512k 1088p25; 1024k 1088p25; 2048k 1264p50; 4096k 1440p50.
- Offline, by picture size: fingers level off by 2M at 25 fps and 4M at 50 fps at every device size; text is set by picture size (1088p needed for 93); 8M buys at most 1 point. Best bitrate per size depends on the lower-bitrate weight (table in the entry above).
- Masked signer (clean background, cropped strip): no gain over plain; fails the half-bitrate / one-lane-up bar. Native full-frame playback stays.

Left open, not started: 2560k and 3072k lanes (on hold by the operator); 25 fps motion judged by eye; wipe transitions; colour tricks; ROI; 2-minute confirmations; dictionary clip; real masters; HEVC and AV1 at these lanes; thresholds, priority order and lower-bitrate weight are the operator's to set. The strip test's label compositing flaw is unfixed.

### 2026-12-21 (UTC): full lines for eight picture sizes, started

The operator asked to focus on the device sizes plus the two sizes above them, and confirmed he meant an encode run. Plan: `experiments/video-sign-settings/head-to-head-x264-device-full.json`. Sizes 720, 816, 912, 1088, 1264, 1440, 1808 and 2160p, every lane from 64k to 8192k at 25 and 50 fps, less the cells already measured: 55 encodes per clip, 110 in all. Same candidate settings, inputs and single 1920x1080 view as the six-size fill. Six cores, low priority. A cell that fails is left out and noted; the run carries on. Results land in `results/2026-12-21-lanes-size-{rev7,dan}.json` and are committed as each clip finishes.

### 2026-12-22 (UTC): full lines for eight picture sizes, results

Both clips finished: 54 of 55 cells each. One slot is unfilled on both clips: 2160p at 50 fps and 64k, which x264 refuses (its estimated minimum for that frame is 65 kbps). Results: `results/2026-12-21-lanes-size-{rev7,dan}.json`. Fingers/text, average of the two clips, single 1920x1080 view:

| 25 fps | 64k | 128k | 256k | 512k | 1M | 2M | 4M | 8M |
|---|---|---|---|---|---|---|---|---|
| 720p | 3/1 | 32/34 | 65/48 | 83/53 | 93/54 | 97/55 | 99/55 | 99/55 |
| 816p | 3/1 | 27/31 | 63/58 | 83/65 | 94/67 | 98/68 | 99/68 | 100/68 |
| 912p | 3/1 | 19/9 | 60/63 | 82/74 | 94/77 | 98/78 | 100/79 | 100/79 |
| 1088p | 3/1 | 11/1 | 52/72 | 80/87 | 93/91 | 99/93 | 100/94 | 100/94 |
| 1264p | 2/1 | 8/1 | 44/68 | 77/87 | 93/93 | 99/94 | 100/95 | 100/95 |
| 1440p | 3/1 | 7/1 | 33/36 | 73/88 | 92/94 | 98/95 | 100/96 | 100/96 |
| 1808p | 5/2 | 6/3 | 17/9 | 63/87 | 89/93 | 98/95 | 100/96 | 100/96 |
| 2160p | 6/19 | 5/6 | 13/6 | 52/77 | 85/94 | 97/96 | 100/97 | 100/97 |

| 50 fps | 64k | 128k | 256k | 512k | 1M | 2M | 4M | 8M |
|---|---|---|---|---|---|---|---|---|
| 720p | 1/1 | 11/4 | 50/43 | 75/50 | 87/54 | 93/54 | 96/55 | 98/55 |
| 816p | 1/1 | 6/1 | 45/46 | 74/60 | 88/65 | 94/67 | 97/68 | 98/68 |
| 912p | 1/1 | 4/1 | 40/49 | 72/68 | 87/75 | 95/78 | 98/78 | 99/79 |
| 1088p | 1/1 | 4/1 | 28/32 | 67/79 | 86/88 | 95/92 | 98/93 | 99/94 |
| 1264p | 3/1 | 5/1 | 16/1 | 61/78 | 85/90 | 94/93 | 98/95 | 99/95 |
| 1440p | 4/11 | 3/1 | 11/1 | 53/76 | 83/90 | 94/94 | 98/96 | 99/96 |
| 1808p | 8/57 | 4/8 | 8/7 | 34/37 | 77/91 | 92/94 | 98/96 | 99/96 |
| 2160p | n/a | 5/24 | 5/8 | 20/16 | 66/89 | 90/95 | 97/97 | 99/97 |

What the lines show. Text is capped by picture size and stops gaining above 1440p at this viewing size: 96 at 1440p, 96 at 1808p, 97 at 2160p. Fingers at any given bitrate fall as the picture gets bigger, up to 2M; from 4M every size reads 97 to 100. So on a 1080p view the two larger sizes buy nothing and cost fingers below 4M. Scoring at a 4K view would be needed to see what they buy on a 4K screen; that was not run. The few high text scores at 64k on large sizes (57 at 1808p 50 fps) sit beside fingers of 8 and are not usable picture.

Page: sample lengths cut again to fit hosted storage (8 s at 512k, 6 at 1M, 4 at 2M, 2 at 4M and 8M). 80 picture-size cells with fingers under 40 on their clip have no hosted sample; the page says so when one is opened. All samples remain on the Mini.

Earlier plans the same day, all superseded and stopped after a few cells: round bitrates (300, 450, 700k); budget-formula bitrates (257, 450, 722k); the doubling ladder on three sizes and four frame rates; six sizes at every lane; a three-size sliding window per lane. Their partial results are kept locally and not used.

Operator rules for the matrix (2026-12-18):

- **Video only.** The signed message is visual and the tracks carry no music, so every encode has no audio stream. Checked: every encode command in both runners passes `-an`; the lossless references, the current output and all eight review clips have zero audio streams. Achieved bitrate is file bytes over duration, so it counts video plus MP4 container overhead and nothing else.
- **Frame-rate floor.** Highest score alone would favour very low frame rates, so the minimum is half the source's real frame rate. The source is really 50 fps, so the floor is 25 fps. The matrix holds 50 and 25 only.
- **Pacing.** 50 and 25 fps divide the true cadence evenly. 60 fps keeps the upload's duplicated sixth frame, and 30 fps (every other frame of that) advances by 2, 2, 1, 2, 2 source frames; both pace motion unevenly. This follows from the duplicate pattern measured in this session; it has not been judged by eye. The lane design drops 60 and 30 fps.

Frame-rate conversion bug found and fixed (2026-12-18, before any half-rate result was reported): with this FFmpeg 9.0 build, the `-r` output option passes the first four source frames and only then starts dropping, so a half-rate encode ran three source frames late against its reference (source frames 0, 1, 2, 3, 5, 7, … instead of 0, 2, 4, …). The 432×240, 25 fps, 128k signer score read 5.6 because of it; with the `fps` filter it reads 32.2. Encode commands now set the rate with `fps=N` in the filter chain. Only half-rate encodes were affected; the 60 fps settings screen was not. First-session 30 fps numbers used a different pipeline and were not rechecked.

How half rate is scored: a 25 fps encode is frame-doubled and compared with the 50 fps reference, so every second frame is a held frame compared with a reference frame that has moved on. The score therefore charges 25 fps for lost motion as well as crediting it for sharper frames. That is a crude stand-in for smoothness and must be confirmed by eye.

Known defect: the runner's `encodeNetMs` over-subtracts decode overhead. Use `encodeWallMs`.

## Process notes

- The operator's research report on x264 settings (five research rounds: x264 docs and source, forum lore, metrics, sign-language literature, x265) is in the repo at `research/sign-language-video/2026-12-18-x264-settings-for-sign-language-video.md`. The catalog and the candidate derive from it and from the first screen.
- Operator rule from 2026-12-18: every research or test round is committed and pushed when it finishes, at least the journal.
- Encoding on the Mac mini is capped at 6 of 12 cores, lowest priority.

### 2026-12-20 (UTC), just after midnight Eastern: findings presentation

Klappy, 05:19 UTC: "How can we simplify and pretend we're done and reverse engineer our findings in an animated webapp as a presentation?" Then, 05:20: "We can showcase our charts somehow." And 05:25: "we can focus on resolution and chart/plot all the bitrates for that resolution ... Two views of the same data."

Built `experiments/video-sign-settings/presentation/` (12 slides, keyboard, buttons and swipe; step-by-step reveals; Chart.js 4.4.1 from cdnjs with a jsDelivr fallback). No new tests were run. Order, conclusion first: device picks; the goal (218.3 h); how quality is scored; the ladder of winners; one bitrate across sizes; library size per bitrate; one size across bitrates (the by-resolution view, line broken where the scoring view changes from 960x544 to 1920x1080 between 256k and 512k, sizes tested at fewer than three bitrates flagged); the overshoot rule; picks and cost; decode headroom and battery; loading, updates and lockdown; what is pending.

Numbers come from the published lane plot page's data (Average of both, default rules) and the device and packaging research doc. Checked: winners and combined scores per lane match the device doc's bitrate key (128k 432p 65.1; 256k 544p 81.2; 512k 1088p 77.7; 1024k 1088p 88.4; 2048k 1264p 93.9, a 0.04 tie with 1088p50; 4096k 1440p 97.7), and the tier scores match (phone 816p25 at 512k 74.3; FHD 1264p50 at 2048k 93.9). One small difference: the doc lists the 8.7 inch tablet at 76.2, the data gives 76.1 (rounding). Library sizes recomputed from the durations file match the size table.

Rendered every chart headless (jsdom with a canvas) in light and dark: no script errors, legends under every chart. Not checked: the hosted page in a real browser, iPhone Safari.

Placeholders left on the page: the cropped-signer test verdict and the phone library pick (512k or 1024k, both at 816p).
