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

Plan: `experiments/video-sign-settings/head-to-head-x264.json`, runner `head-to-head-v2.mjs`. Sizes 960×544, 1280×720, 1616×912 × 60, 50, 30, 25 fps × 128, 256, 512, 1024, 2048, 4096k (216 encodes). Each encode is scored at a 1616×912 view and a 960×544 view. Three x264 rows: the candidate (first session's recommendation), the control, and the round-2 refinement (candidate + psy-rd 0.5:0.15, chroma-qp-offset 7, preset slower) as an extra.

Provenance of the values: sizes are the sign-family rungs; 60 and 30 fps, 450k, and the encoder base come from the planning document; 50 and 25 fps were added because the source is 50 fps; bitrates are a doubling ladder chosen by the operator on 2026-12-18, replacing first my round numbers (300k, 700k) and then the budget-formula values (257k, 450k, 722k), which he judged too tied to one example; the top stays under about half the 4K source bitrate (7–10 Mbps). Operator direction on 2026-12-18: H.264 only for this run; HEVC and AV1 dropped.

Operator rules for the matrix (2026-12-18):

- **Video only.** The signed message is visual and the tracks carry no music, so every encode has no audio stream. Checked: every encode command in both runners passes `-an`; the lossless references, the current output and all eight review clips have zero audio streams. Achieved bitrate is file bytes over duration, so it counts video plus MP4 container overhead and nothing else.
- **Frame-rate floor.** Highest score alone would favour very low frame rates, so the minimum is half the source's real frame rate. The source is really 50 fps, so the floor is 25 fps. The matrix holds nothing below 25.
- **Pacing.** 50 and 25 fps divide the true cadence evenly. 60 fps keeps the upload's duplicated sixth frame, and 30 fps (every other frame of that) advances by 2, 2, 1, 2, 2 source frames; both pace motion unevenly. This follows from the duplicate pattern measured in this session; it has not been judged by eye. The 60 and 30 fps rows stay in the matrix, flagged, for the operator to decide.

Known defect: the runner's `encodeNetMs` over-subtracts decode overhead. Use `encodeWallMs`.

## Process notes

- The operator's research report on x264 settings (five research rounds: x264 docs and source, forum lore, metrics, sign-language literature, x265) is in the repo at `research/sign-language-video/2026-12-18-x264-settings-for-sign-language-video.md`. The catalog and the candidate derive from it and from the first screen.
- Operator rule from 2026-12-18: every research or test round is committed and pushed when it finishes, at least the journal.
- Encoding on the Mac mini is capped at 6 of 12 cores, lowest priority.
