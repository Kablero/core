"""The Nmap Tracker integration."""

from typing import TYPE_CHECKING, Final

from homeassistant.const import Platform
from homeassistant.util.hass_dict import HassKey

if TYPE_CHECKING:
    from . import NmapTrackedDevices

DOMAIN: Final = "nmap_tracker"

PLATFORMS: Final = [Platform.BUTTON, Platform.DEVICE_TRACKER, Platform.SENSOR]

# Tracked devices are keyed by MAC across every config entry, so the registry
# is shared rather than owned by any one entry.
NMAP_TRACKER_DATA: HassKey[NmapTrackedDevices] = HassKey(DOMAIN)

# Interval in minutes to exclude devices from a scan while they are home
CONF_HOME_INTERVAL: Final = "home_interval"
CONF_OPTIONS: Final = "scan_options"
CONF_HOSTS_LIST: Final = "hosts_list"
CONF_HOSTS_EXCLUDE: Final = "hosts_exclude"
CONF_MAC_EXCLUDE: Final = "mac_exclude"
DEFAULT_OPTIONS: Final = "-n -sn -PR -T4 --min-rate 10 --host-timeout 5s"


# User friendly scan fields that replace the raw flags above
CONF_SCAN_SPEED: Final = "scan_speed"
CONF_HOST_TIMEOUT: Final = "host_timeout"
CONF_RESOLVE_HOSTNAMES: Final = "resolve_hostnames"
SCAN_SPEEDS: Final = {"normal": "-T3", "aggressive": "-T4", "insane": "-T5"}
DEFAULT_SCAN_SPEED: Final = "aggressive"
DEFAULT_HOST_TIMEOUT: Final = 5

TRACKER_SCAN_INTERVAL: Final = 120
