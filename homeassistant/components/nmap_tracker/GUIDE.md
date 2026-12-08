# Using Nmap Tracker

Nmap Tracker finds devices on your network by scanning it. Each entry can start a scan on demand and shows when the last scan finished.

## Scan now

Open the Nmap Tracker device and press **Scan now**. A scan starts immediately, without waiting for the next interval. Devices found on the network update in the same way as after a scheduled scan.

A second press while a scan is already running waits until that scan finishes. Two scans do not run at the same time.

## Last scanned

**Last scanned** is the time the last scan finished. It updates after **Scan now** and after a scheduled scan.

If a scan fails, the time stays where it was and Home Assistant logs `Nmap scanning failed`. Devices that were already home stay home. The next successful scan moves the time forward.

The time is cleared when Home Assistant restarts.

## What to scan

When you add the integration, the form asks for:

- **Networks to scan.** An address (`192.168.1.10`), a network (`192.168.1.0/24`), or a range (`192.168.1.10-50`).
- **Addresses to skip.** These are never scanned.
- **MAC addresses to ignore.** These can be seen on the network, but they are not tracked. An invalid MAC address shows "Invalid MAC address."
- **Recheck home devices every (minutes).** How long a device that is already home is left out of later scans. `0` includes it every time. A longer gap is easier on phone batteries.
- **Raw configurable scan options for Nmap.** Extra Nmap flags. Leave the default unless you know the Nmap command line.

Open **Configure** on the integration to change two more settings:

- **Scan interval (seconds).** How often a scan runs, from 10 to 3600. The default is 120. A shorter interval reacts faster and creates more traffic.
- **Mark as away after (seconds).** How long a device must be missing before it is marked not home. Too short a value can mark a device away while it is still on the network.
