---
title: "Upstream report draft: cargo-mobile2 waits forever for init.svc.bootanim on a snapshot-booted emulator"
status: draft
target: https://github.com/tauri-apps/cargo-mobile2/issues/new
updated: 2026-12-14
---

Draft to post by hand on `tauri-apps/cargo-mobile2`; no matching issue was found there or in `tauri-apps/tauri` on 2026-12-14 (search: "bootanim"). The ShipGlows DevServer works around it by refusing a quick-boot emulator (commit f664ecd9).

---

**Title:** `tauri android dev` hangs forever before installing on an emulator resumed from a quick-boot snapshot (`wait_device_boot` polls `init.svc.bootanim` with no deadline)

### Summary

On an Android emulator that was resumed from a quick-boot snapshot, `tauri android dev` builds the APK and then never installs or launches it. The process stays alive and silent. The cause is `Device::wait_device_boot` in `src/android/device.rs`: it loops until `adb shell getprop init.svc.bootanim` prints exactly `stopped`. A snapshot resume never runs the boot animation, so that property is empty and the loop never ends.

### Environment

- `@tauri-apps/cli` 2.12.4, Windows 11, Android SDK emulator, AVD API 36 (`sdk_gphone64_x86_64`)
- Emulator started from its default quick-boot snapshot
- `adb -s emulator-5554 shell getprop sys.boot_completed` → `1`
- `adb -s emulator-5554 shell getprop init.svc.bootanim` → *(empty)*

### Steps to reproduce

1. Start an AVD with quick boot (the default), so it resumes from a snapshot.
2. Check `getprop init.svc.bootanim`: it is empty, while `sys.boot_completed` is `1`.
3. Run `tauri android dev` targeting that emulator.

### Expected

The APK is installed and the app starts, as it does on a physical device or a cold-booted emulator.

### Actual

Gradle finishes and `app-x86_64-debug.apk` is written, then nothing happens. No `adb install` runs, no error is printed, and the command waits indefinitely. Running `adb install -r <apk>` by hand works right away.

### Cause

`run_with_application_id_suffix` calls `wait_device_boot` for every serial starting with `emulator`:

```rust
fn wait_device_boot(&self, env: &Env) {
    loop {
        // adb shell getprop init.svc.bootanim
        ...
        if output.status.success() {
            let stdout = String::from_utf8_lossy(&output.stdout);
            if stdout.trim() == "stopped" {
                break;
            }
            sleep(Duration::from_secs(2));
        }
        ...
    }
}
```

- `init.svc.bootanim` is only set once the boot animation service has run. A snapshot resume skips it, so the value stays empty forever.
- There is no deadline.
- When `getprop` exits with a failure status, the loop retries without the 2 s sleep.

### Suggested fix

- Treat the device as booted when `sys.boot_completed` is `1`, the property commonly used to detect a finished boot (set on snapshot resumes too). Keep `init.svc.bootanim == "stopped"` as an alternative signal.
- Add a deadline (for example 120 s), then either continue with the install or fail with a clear message naming the emulator and suggesting a cold boot.
- Sleep between attempts in every branch, including when `getprop` fails.

### Workaround

Cold-boot the emulator (`emulator -avd <name> -no-snapshot-load`, or Device Manager > Cold Boot Now), or install the built APK by hand with `adb install -r`.
