---
title: "Sign-Language Presets Session — Static Backdrop, 60 fps, Seconds-Not-Frames, and the First Settings Screen"
date: 2026-12-18
status: working
mode: handoff
derives_from: canon/planning/2026-12-17-sign-language-video-presets.md
complements:
  - canon/planning/2026-10-04-sovee-video-policy-correction.md
  - experiments/video-sign-settings/README.md
---

# Sign-Language Presets Session — Static Backdrop, 60 fps, Seconds-Not-Frames, and the First Settings Screen

> A session that began as an Android emulator setup for testing the BCS offline ISL Bible app. It turned into the first work on sign-language presets for transcode-mcp. The ISLV YouTube channel's 4K60 uploads served as proxy sources, and Daniel 1 was the measured excerpt. All encoding ran locally with the repo's recipe conventions; nothing was deployed.
>
> Measured results:
>
> - The keyed backdrop is truly static and the audio is silence.
> - 60 fps costs only +14.5% bytes at equal CRF. Matching per-frame detail costs about +45%.
> - Resolution overshoot helps the static label and hurts the moving signer at 60 fps.
> - Cropping and ROI saved nothing.
> - HEVC is a modest gain, not a large one.
> - A one-at-a-time screen of about 45 x264 controls found a cheap combination: `aq-strength=0.2`, `qcomp=0.4`, `chroma-qp-offset=6`, `ref=0.2 s` on preset medium. It gains +2.1 signer-region VMAF and +8.2 label VMAF at the same bytes.
>
> Operator directions recorded:
>
> - 60 fps is preferred.
> - Round resolution up and bitrate down.
> - Frame-counted controls are declared in seconds.
> - GOP stays 30 s.
> - H.264 is the delivery codec, with HEVC as a baseline only.
> - The untuned x264 controls are to be documented and tested.
>
> The structured rows live in `canon/encodings/2026-12-18-sign-language-presets-session.tsv`.

---

## Summary — What Carried Through

The service's lazy video path refuses the ISLV sources on host, source size, time and output limits. Those are mechanical fixes for later. The decision work is the settings.

This content puts the whole budget on one signer and a label, because the backdrop is already almost free (0.6% of backdrop pixels change between frames; P-skip handles it). Every winning setting moves bits away from what the default x264 heuristics protect (the flat gradient) toward edges, hands and text, or strengthens mbtree propagation:

- AQ strength 0–0.2
- qcomp 0.3–0.5
- a positive chroma QP offset

Frame-rate normalization is right in principle but bought only +0.15 here. Region-of-interest via `addroi` and cropping did nothing for bytes. VMAF is known to reward psy-off and AQ-off. It cannot judge frame rate and is not validated for sign language. Every winner therefore still needs CAMBI banding checks and review by Deaf signers on phones before any preset is promoted.

## Session Arc

1. **Emulator and app.** We set up Android Studio, the AVD `BCS_SignBible_Play` (Play image, 96 G data partition) and the offline ISL app `com.islbiblemobile.app`. Its download library returned HTTP 503. The operator signed in to Google Play personally.
2. **Proxy sources.** We downloaded the NT and Daniel (book plus 51 matched dictionary entries) from the ISLV YouTube channel at the highest quality (VP9 2160p60, Opus) as temporary proxies. We estimated storage for the whole channel and a transcode ladder (about 1.3 TB, so a 4 TB external NVMe was recommended).
3. **Service gap analysis.** The lazy path blocks on the approved-host allowlist, the 256 MiB source cap, the 120/300/600 s time limits and the 60 MiB output cap. It also pins 25 fps, while the lazy cadence policy would pick 30.
4. **Planning document.** We wrote `canon/planning/2026-12-17-sign-language-video-presets.md` with source observations, the motion map and a bounded experiment.
5. **Operator: 60 fps.** At CRF 23, 60 fps cost +14.5% bytes. At 380k, 60 fps lost about 5 signer points. We recorded the direction and the bracket.
6. **Operator: round up resolution, round down bitrate.** At 60 fps and equal-ish bytes, the 544 fit beat 720/912 on the signer at both 544 and 912 view sizes. The overshoot won on the static label at the 912 view. At 30 fps and equal bytes, the overshoot was break-even on the signer and +9 on the label at the 912 view.
7. **Tricks round.** Audio silence costs about 4 kbps, so dropping it saves little. Time-normalized lookahead/ref gave +0.15. Encoder effort gave +1. ROI gave 0 for the signer and wrecked the label. A 4:3 crop gave 0. HEVC Main10 at 450k was about equal to x264 on the signer and +5 on the label; at 300k it lost about 5 on the signer.
8. **Operator: seconds, not frames.** GOP, lookahead, ref, bframes, cplxblur and qblur are declared in seconds. merange is pixels per second, the inverse case. ref is clamped by the H.264 level.
9. **Operator: GOP.** The operator historically used 10 s with scenecut at Sovée. The decision for now is 30 s.
10. **Operator: hundreds of untuned settings.** We built `experiments/video-sign-settings/` (catalog, policy, tests, resumable runner) following the repo's experiment pattern, and ran 112 + 17 single-setting jobs plus 8 combinations on a 30 s cut.
11. **Research.** Five parallel researchers covered x264 docs and source, two decades of forum lore, metric pitfalls and industry practice, sign-language video literature, and x265 baselines. The report is outside the repo, at `reports/x264 settings for sign language video.md` in the operator's iCloud Drive (CloudDocs), with notes alongside.

## Measured Tables (30 s screen, 960×544, 60 fps, 450k, two-pass)

The control scored 68.90 on the signer and 82.01 on the label. Every row passed the ±5% rate gate.

| Change | Signer Δ | Label Δ |
| --- | ---: | ---: |
| tune=ssim (psy off) | +1.43 | +2.79 |
| aq-mode=0 / aq-strength 0–0.2 | +1.34 to +1.39 | +4.72 to +5.60 |
| tune=animation | +1.27 | +3.37 |
| preset=veryslow | +1.16 (1.6× time) | +1.45 |
| chroma-qp-offset 6–12 | +0.74 to +1.05 | +0.97 to +1.39 |
| HEVC Main10 medium (baseline) | +0.90 (2.7× time) | +1.51 |
| qcomp 0.3–0.5 | 0 to +0.18 | +3.81 to +6.66 |
| qcomp 0.2 | −0.31 | +8.68 |
| psy-rd 0 | +0.65 | +0.88 |
| deblock (any tested) | within ±0.25 | within ±0.7 |
| mbtree=0 | −1.68 | −13.16 |
| scale flags=area | −2.09 | −14.20 |
| aq-strength 1.5 | −2.37 | −5.06 |

Combinations (30 s):

| Combination | Signer | Label |
| --- | ---: | ---: |
| aq-strength 0.2 + qcomp 0.4 | 70.20 | 89.52 |
| + chroma-qp-offset 6 | 70.81 | 89.95 |
| + ref 0.2 s (12 at 60 fps) — **candidate** | **70.98** | **90.25** |
| veryslow + aq 0.2 + qcomp 0.4 + cqo 6 | 70.81 | 90.10 |
| same + psy-rd 0 | 70.97 | 90.57 |
| veryslow + aq 0 + qcomp 0.3 + cqo 6 | 70.56 | 91.53 |
| tune animation + veryslow + qcomp 0.4 + cqo 6 | 69.88 | 88.10 |

**120 s confirmation:** Daniel 1 at 60–180 s, 960×544, 60 fps, 450k target.

| Case | Achieved | Signer | Label | Full |
| --- | ---: | ---: | ---: | ---: |
| control | 455.6 kbps | 71.05 | 83.30 | 78.45 |
| candidate | 454.8 kbps | **72.84 (+1.79)** | **90.72 (+7.42)** | 79.82 |

The gain holds on the full excerpt, slightly smaller than in the 30 s screen.

## Mistakes and Corrections Worth Keeping

- **Audio.** We first claimed silent audio cost 10–20% of the file. Measured, ffmpeg AAC encodes silence at about 4 kbps.
- **HEVC.** We first predicted a 30–50% saving. Measured, it was about equal on the signer at the same bytes.
- **zsh modifiers.** `$h:f` in zsh is a filename modifier. Use `${h}` in scripts; this broke two runs.
- **x264-params separators.** Values containing `:` (psy-rd, deblock) must use `,` inside `-x264-params`. Nine jobs failed until this was fixed.
- **AQ off is not off.** `aq-mode=0` with mbtree on becomes AQ at strength 0 inside x264. FFmpeg skips `addroi` when aq-mode=0, so to combine them use `aq-mode=1:aq-strength=0`.
- **Two reference-frame counts.** The DPB claims of 5 vs 6 refs at 912p60 are both right, for 1620 vs 1616 width.

## Open Items

See the TSV `O-open` rows. In priority order:

1. Review the side-by-side by eye (the 120 s confirmation is done: +1.79 / +7.42).
2. Add CAMBI and percentile pooling.
3. Test label-first ROI with signer −3 to −6 QP.
4. Build a stronger x265 baseline (slower, flat-content variant).
5. Run 30 fps vs 60 fps and fit vs fit+1 as a small grid with the candidate settings.
6. Review by Deaf signers.
7. Record rights before hosting.
8. Set the source-class limits.
