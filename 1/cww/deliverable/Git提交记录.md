## 5775bd2 chore(build): bootstrap reproducible ESP-IDF project

- 时间: 2026-12-28 22:01:31 +0800

## 456df9a feat(core): add single-controller memory workflow

- 时间: 2026-12-28 22:19:40 +0800

## aae4073 test(core): verify controller on ESP32-S3-EYE

- 时间: 2026-12-28 23:37:22 +0800

## 1c556ad feat(camera): serialize capture, verify recovery and export real RGB565

- 时间: 2026-12-29 14:36:00 +0800
Adds the single-owner camera component, snapshot SHA-256, USB serial frame export, restore/loss recovery tests on ESP32-S3-EYE, and scoped -O1 workarounds for the GCC 14.2 IRA ICE in SDK esp_lcd and esp-dsp C sources (no SDK edits).

## bae07bc feat(infer): run real catdog model from dedicated flash partition

- 时间: 2026-12-29 14:36:04 +0800
Links esp-dl classifier against the 2372224-byte model stored in the catdog data partition, adds a serial test trigger (source=test, same state machine as GPIO0), repartitions 8MB flash with measured app/model/srmodel sizes, and removes the duplicate model copy.

## d5d58bf feat(record): capture real 10-second I2S audio and export PCM

- 时间: 2026-12-29 14:44:03 +0800
Adds the single-owner I2S microphone recorder with DMA-buffer-aligned 20 ms reads (fixes partial-read timeouts, drift 1%), PSRAM PCM buffer, RMS/peak/SHA-256 stats and chunked serial export decoded to WAV by tools/export_wav.py.

## cfadc1c feat(storage): save memory record atomically to SD memory_pendant/

- 时间: 2026-12-29 14:49:33 +0800
Mounts the existing FAT card without formatting, auto-allocates the next memory_NNNNNN index, writes rgb565/wav/txt via temp+fsync+readback SHA-256+rename, verifies the published files from the card, rolls back only its own files on any failure, and writes metadata last as commit marker.

## 31b33bd feat(voice): integrate WakeNet+MultiNet with runtime-injected commands

- 时间: 2026-12-29 15:16:05 +0800
Adds mp_voice (single-mic AFE, Hi ESP wake word, MultiNet7 CN with 3 runtime commands pai zhao/ji lu/qu xiao via esp_mn_commands API), CANCEL transition LISTENING->FEEDBACK, shared-mic arbitration with mp_recorder, -Os build, WebRTC VAD and measured 8MB repartition. Wake phrase hardware check is the next step.

## edac32c fix(voice): boost front-end gain and lower wake threshold after live test

- 时间: 2026-12-29 15:58:46 +0800
Real wake phrase was inaudible to WakeNet with the quiet on-board mic (ambient -41 dBFS). Adds +12 dB saturating gain on the AFE feed only, wake threshold 0.45, idle/listen telemetry with memory, and suppresses paused-fetch noise. Verified on hardware: wake Hi ESP, commands pai zhao / ji lu / qu xiao, cat 0.99, dog 0.90, cancel path.

## ef4b3dc feat(study): compare partition, embed and sdcard model storage

- 时间: 2026-12-29 22:44:51 +0800
Adds build-time MP_MODEL_MODE (partition/embed/sdcard) and study sdkconfig/partition files, aligned in-flash embedding, SD model export/verify, atomic record writes with rollback, and the serial stress harness. Study builds exclude mp_voice so model load and memory deltas are isolated from the voice front-end; the default build remains partition + voice ON.

## ee95098 fix(voice): emit WAKE and COMMAND detection acceptance markers

- 时间: 2026-12-29 22:49:39 +0800
Adds the exact [WAKE] DETECTED and [COMMAND] DETECTED log lines required by the acceptance sheet, keeps the existing telemetry, and labels the final boot log stage=MP_FINAL. Rebuilt and flashed partition-mode formal firmware; boot verifies model partition, srmodels, 3 injected commands, SD mount and full pipeline.

## 34b2b68 docs(report): add final report, storage comparison and acceptance docs

- 时间: 2026-12-29 22:55:33 +0800
Adds the full Memory Pendant report with measured B1/B2/B3 and stability data, the three-way model storage comparison, the P0-P8 acceptance table, the video shooting script, and a submission packaging script that preserves .git while excluding build/cache directories.

## 15e45e2 docs(manifest): add final directory structure and evidence index

- 时间: 2026-12-29 22:56:14 +0800
Documents the submission ZIP layout, tracked source files, evidence index and pre-submission checklist. Keeps report.md and docs in the repository while the packaging script puts report.md at the archive root.

## 93b7f44 docs(report): record 35-minute soak test results

- 时间: 2026-12-29 23:25:37 +0800
Fills C2 with the 35-minute formal-firmware run: single reset, no panic/WDT/error, steady internal free 108495/largest 31744 and PSRAM free 201052/largest 108544 from 1 min to 35 min, plus post-restore catdog partition prefix check.

## 8ff4988 docs(manifest): refresh post-soak checklist and commit count

- 时间: 2026-12-29 23:26:07 +0800
Keeps the manifest aligned with the restored formal firmware, completed 35-minute soak run and packaging dry run.

## 721b2e6 docs(report): fill student name, ID, college and class in header

- 时间: 2026-12-30 17:14:55 +0800
Fills report.md header with 胡楚宁 / 2023400131 / 信息与通信学院 / 智能创造实验班; no template, technical content or measured data changed.

## 3f82343 docs(final): sync acceptance sheet, manifest and video script for programmatic video and ZIP

- 时间: 2026-12-30 17:21:11 +0800
Updates docs/acceptance_P0_P8.md (P8 completed, programmatic video and ZIP noted, live SD-removal retest kept as optional), docs/final_manifest.md (programmatic video, identity filled, packaging checklist) and docs/video_script.md (programmatic-vs-live comparison, kept as reshoot guide).

## 91a0b18 docs(final): align commit count and final delivery state

- 时间: 2026-12-30 17:21:55 +0800
Aligns commit count (18) and final delivery state in docs/acceptance_P0_P8.md and docs/final_manifest.md after the ZIP packaging check.

## 28d3d85 docs(final): correct storage confidences and evidence wording from raw logs

- 时间: 2026-12-30 22:44:00 +0800
Aligns report.md and docs with the original P7/P8 logs: Embed cat 0.919642, SD cat 0.909907 (first) / 0.893309 (reboot) / 0.914901 and 0.880797 (2-flow stress), partition cat 0.946597 kept separate; removes the time_uptime_us placeholder by recording the log-verified value 16515339 and how it was recovered; documents the [WAKE]/[COMMAND] DETECTED evidence gap as code+binary present but no raw-log sample; marks LCD text as code-path inference; refreshes manifest/acceptance/video-script numbers to the 3:58.0 programmatic video and 19 commits.
