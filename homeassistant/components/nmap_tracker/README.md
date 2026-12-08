# Nmap Tracker

We extended Home Assistant's Nmap Tracker so a user can run a scan without waiting for the interval, see when the last scan succeeded, and set the scan without typing a raw Nmap flag string.

The upstream base is `162089a`. GA3 is `0d7cba6`, which added Scan now and Last scanned. GA4 adds the named scan fields, clearer labels on the other options, and tests for a failed scan.

## Scan now

Each config entry has a **Scan now** button. It calls `NmapDeviceScanner.async_scan()`, the same method the scheduled scan uses, so the press does not wait for the 120 second interval. Device trackers still update through the existing scan path.

## Last scanned

Each entry has a **Last scanned** sensor on the same device as the button. The scanner sets `last_scan` only after a scan returns, and the sensor writes its state from that signal.

A failed scan logs `Nmap scanning failed` and leaves the previous time in place. Devices that were already home stay home. The next successful scan moves the timestamp again.

The time is stored in memory, so a restart clears it. A failed first scan can still mark devices that were never seen as not home. That is the GA2 finding B5, and this work does not change it.

## Scan fields

The setup and options forms ask for three scan settings. `build_scan_options()` in `__init__.py` turns them into the flag string the scanner already expected, so the button, the sensor, and `device_tracker.py` stay as they were.

| Field | Flags |
| --- | --- |
| Scan speed | Normal `-T3`, Fast `-T4` (default), Fastest `-T5` |
| Max wait per device | `--host-timeout`, 1–60 seconds, default 5 |
| Show device names | DNS lookup. Off keeps `-n` |
| Extra Nmap options | Optional raw flags, appended after the settings above |

The old default was `-n -sn -PR -T4 --min-rate 10 --host-timeout 5s`. Ping scan (`-sn`), ARP (`-PR`), and `--min-rate 10` stay fixed. Faster speeds can miss devices that answer slowly, such as phones in power saving. Turning on device names makes each scan slower.

An entry created before these fields has no scan speed stored. `build_scan_options()` then returns the existing `scan_options` string, so an update keeps the previous flags.

The other fields were relabelled in `strings.json`: Networks to scan, Addresses to skip, MAC addresses to ignore, Recheck home devices every (minutes), Mark as away after (seconds), and Scan interval (seconds). Each has a one-line description under the field. A bad address still fails validation. A bad MAC address now reports "Invalid MAC address." The raw options field is last on the form.

## Tests

The tests live in `tests/components/nmap_tracker/test_init.py`. Only `PortScanner` is mocked, so the button, sensor, and scanner run as real code.

- `test_scan_creates_entity` checks that a host found by a scan becomes a device tracker.
- `test_scan_button_updates_last_scanned` checks that Scan now sets Last scanned.
- `test_failed_scan_keeps_previous_result` checks that a failed scan keeps Last scanned and home, logs the error, and that the following scan updates Last scanned again.

## Left out

Scan now presses that arrive during a running scan wait on the scanner lock, so two scans do not run at once for one entry. There is no test for that yet. Last scanned is not restored after a restart.
