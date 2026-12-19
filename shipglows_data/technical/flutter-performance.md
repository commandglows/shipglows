---
artifact: technical_module_context
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-19"
updated: "2026-12-19"
status: active
source_skill: 900-shipglows-core
scope: flutter-performance
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems: [tools/measure_flutter_windows.ps1, tools/flutter_profile_probe.dart, tools/shipglows_flutter_audit.py]
depends_on: []
supersedes: []
evidence: ["tools/flutter_profile_probe_test.dart", "tools/test_shipglows_flutter_audit.py"]
next_review: "2027-01-19"
next_step: none
---

# Flutter performance across apps

Use the [engineering baseline](../../skills/references/flutter-engineering-playbook.md#performance-prevention-baseline) at creation and the [performance audit](../../skills/010-sg-technical/references/performance-audit-playbook.md) for diagnosis. Pick a representative interaction, a fixed data set, one target and one display refresh rate. Keep a short scenario name with a version when the gesture or workload changes. Check whether a shared package owns the cause before duplicating a fix.

## Readiness regression tests

Hold an optional dependency open with a completer in a widget test. Exercise the primary action before releasing the dependency. Check late completion or failure after disposal. The DreamGlows test opens idea capture with a local document while Google Calendar is pending. GoCharbon opens an existing challenge while daily status is pending. Keep the readiness decision in the product. Simulated durations never enter the performance snapshot.

## Automatic local follow-up

Open Radars & Audits → Flutter in the Windows ShipGlows app linked to Core. Select a project and the actual display frequency, then enable automatic tracking per project. Settings live beside the snapshot in `flutter-auto.v1.json`. Disable tracking before moving to another display or running a manual benchmark. Enable it again with the correct frequency afterwards. The app cannot detect monitor changes.

While ShipGlows is open with tracking enabled, it checks the managed registry every 20 seconds and scans portfolio revisions every five minutes. A commit affecting the app or sibling packages makes old evidence stale on rescan. Rebuild a clean, managed Windows development Profile session for new evidence. No session is launched or stopped by this loop. Each new eligible launch triggers three five-second window resizes. Leave the window restored and idle. If capture fails, restore the window and use Mesurer to retry. The local bridge requires Python, PowerShell 7, Git, Dart and the managed CLI. From the linked Core checkout, `python tools/flutter_perf_loop.py scan` refreshes inventory and `python tools/flutter_perf_loop.py tick --project dreamglows` checks the enabled pilot. A manual `measure --project dreamglows --hz 100` uses that frequency even when tracking is disabled.

The radar retains up to 12 previous aggregates per app. Compare with a fresh different revision on the same platform, device label, frequency, duration and scenario. Three runs on both sides allow a warning for a rise of at least five percentage points in slow frames or a build/raster p95 increase of at least 20% and 2 ms. First useful content needs three distinct paired launches per revision and a rise of at least 20% and 100 ms. Confirm alerts on the same hardware and cache state. The local device label cannot establish those conditions. Record changes to external engine checkouts separately. Resize results cover desktop layout only.

## Managed Windows capture

Run in PowerShell 7 from the linked ShipGlows checkout. Revision tracking uses the last commit touching the app or its repository’s sibling packages directory. Record any external path dependency changes separately. Choose a clean app revision and a descriptive, non-personal device label. Check the registry and the project's runtime declarations first. Reuse an existing development profile or start one for an idle app. A profile starts from compiled sources. Rebuild the managed session after changing the revision. Keep active debug sessions available to their owners.

```powershell
$app = 'C:\Users\Diane\ShipGlows\dreamglows\app'
s start -ProjectPath $app -FlutterDevice windows -FlutterMode profile
$batch = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
1..3 | ForEach-Object {
    ./tools/measure_flutter_windows.ps1 -ProjectPath $app -Device desktop-a -Hz 100 -Samples $batch
}
python tools/shipglows_flutter_audit.py portfolio .. --samples $batch
s stop -ProjectPath $app -FlutterDevice windows
```

Use the **actual** refresh rate of the window's display. Stop only sessions started for the capture. The default `window-resize` scenario exercises a restored desktop window for five seconds at 1200–1440 by 800, then restores its dimensions. It measures layout and rendering under resize. To measure a product interaction, pass e.g. `-Scenario scroll-library-v1 -Seconds 10` and replay that exact gesture at the capture signal. Run one app at a time after builds finish. Collect fresh batches per comparison. Use three independent launches to establish startup, with the same cache and sign-in conditions. Repeat gestures within a launch count only for interaction statistics.

The script pipes managed status directly to the SDK-only local probe. Keep endpoint URLs and raw VM traces private. Only the sanitized JSON samples are needed for aggregation. Archive approved summaries, clean temporary batches and remove newly generated raw build outputs after verification.

## Interpretation

- One sample records Flutter.Frame events for the main isolate whose build begins inside the VM interval. A frame exceeds the budget when build or raster individually takes longer than 1000 / Hz milliseconds. This measures rendering work. Displayed frame drops and click-to-response latency require separate evidence.
- Build, raster and total span use the nearest-rank 95th percentile in milliseconds. The portfolio takes the median of each run's result. Match scenario, device, refresh rate, duration and platform. Compare separate revisions using separate snapshots.
- Startup starts at Flutter's `Framework initialization` trace event. `Rasterized first useful frame` means the first Flutter frame, which can still be a loading screen. For useful content, import `package:shipglows_diagnostics/performance.dart` and call `markFirstUsefulContent()` in a post-frame callback after checking that the current screen is mounted, its data is ready and its primary action is available. The shared engine emits `ShipGlows.FirstUsefulContent` once per isolate in profile mode without a payload. This marks the framework callback, not a hardware presentation timestamp. A loading screen or blocking recovery prompt does not qualify. Missing or evicted trace markers remain unknown.
- The portfolio command accepts the directory containing the app repositories. Supply one JSON sample per file. Use `--startup-samples <directory>` for captures made immediately after launch. Only their startup markers contribute, once per launch, so warm-up frames never enter interaction percentiles. Use `--no-save` for preview or `--snapshot <file>` for isolated comparisons. A complete inventory replaces the previous app list. A scan rooted at one Git repository or its app directory retains the other projects. A rescan preserves prior measurements for the same apps and marks changed revisions or results older than 30 days stale. Fewer than three independent startup pairs gives partial coverage. Coverage describes evidence, never a speed rating.
- The local Flutter tab reads `ShipGlows/AuditHistory/flutter-audit.v1.json` under Windows local app data or `shipglows/audit-history/flutter-audit.v1.json` under XDG state. Refresh after collection. A scan alone collects no timings.

For mobile use a managed profile on a representative physical device and [Flutter DevTools](https://docs.flutter.dev/tools/devtools/performance). For Web use [Chrome DevTools performance traces](https://docs.flutter.dev/perf/web-performance). The Windows collector covers neither target. Keep their results separate.
