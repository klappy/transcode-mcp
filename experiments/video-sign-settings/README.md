# Sign-language encoder settings screen (local)

Planning: `canon/planning/2026-12-17-sign-language-video-presets.md`. This is a local, one-at-a-time screen of x264 settings for sign-language video: a keyed signer on a static gradient, with a fixed text label and no cuts. Nobody has optimized most of these settings in the cookbook yet. Results are diagnostic screening evidence, not qualification. Winners still need confirmation on the full excerpt, a combination run, and review by Deaf signers.

- **Delivery codec is H.264.** HEVC Main and Main10 run once per screen as baseline comparison rows only.
- **`catalog.json`** lists every setting with its unit, candidate values and hypothesis. Frame-counted controls are declared in **seconds** and converted per output fps (`policy.mjs`). Motion range is declared in pixels per second. `ref` is clamped to the phone-class H.264 level.
- **`run.mjs`** runs the control, then each catalog value alone. It uses two-pass ABR at the target rate and scores VMAF for the full frame, the signer box (center 60% × 90%) and the verse label (4× upscaled crop) against a lossless reference at the fit raster. Results append to `results.jsonl` and the run resumes after interruption. Outputs are deleted after scoring.
- **Rate gate:** rows outside ±5% of target are marked `withinGate: false` and are diagnostic only.
- Run `node --test experiments/video-sign-settings/policy.test.mjs` for the non-encoding tests.

```
node experiments/video-sign-settings/run.mjs --source <lossless 1616x912 60fps> --reference <lossless 960x544 60fps> \
  --out <dir> --seconds 30 --kbps 450 --fps 60 --width 960 --height 544 --ffmpeg <ffmpeg with libx264, libx265, libvmaf>
```

The ISLV sources are not in this repo. First screen: Daniel 1 (`Trlm_0WBNfM`, SHA-256 `327be740…70e0`), 60–90 s, run locally on 2026-12-18 with ffmpeg 9.0 (imageio-ffmpeg build).
