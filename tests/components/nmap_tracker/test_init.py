"""Tests for the nmap_tracker component."""

import asyncio
import logging
import threading
from typing import Any
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
from nmap import PortScannerError
import pytest

from homeassistant.components.nmap_tracker.const import (
    CONF_HOME_INTERVAL,
    CONF_HOSTS_EXCLUDE,
    CONF_HOSTS_LIST,
    CONF_MAC_EXCLUDE,
    CONF_OPTIONS,
    DEFAULT_OPTIONS,
    DOMAIN,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_EXCLUDE, CONF_HOSTS, STATE_HOME
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component

from tests.common import MockConfigEntry


async def test_migrate_entry(hass: HomeAssistant) -> None:
    """Test migrating a config entry from version 1 to version 2."""
    mock_entry = MockConfigEntry(
        unique_id="test_nmap_tracker",
        domain=DOMAIN,
        version=1,
        options={
            CONF_HOSTS: "192.168.1.0/24,192.168.2.0/24",
            CONF_HOME_INTERVAL: 3,
            CONF_OPTIONS: DEFAULT_OPTIONS,
            CONF_EXCLUDE: "192.168.1.1,192.168.2.2",
        },
        title="Nmap Test Tracker",
    )

    mock_entry.add_to_hass(hass)
    # Prevent the scanner from starting
    with patch(
        "homeassistant.components.nmap_tracker.NmapDeviceScanner._async_start_scanner",
        return_value=None,
    ):
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()

    # Check that it has a source_id now
    updated_entry = hass.config_entries.async_get_entry(mock_entry.entry_id)

    assert updated_entry
    assert updated_entry.version == 1
    assert updated_entry.minor_version == 2
    assert updated_entry.options == {
        CONF_EXCLUDE: "192.168.1.1,192.168.2.2",
        CONF_HOME_INTERVAL: 3,
        CONF_HOSTS: "192.168.1.0/24,192.168.2.0/24",
        CONF_HOSTS_EXCLUDE: ["192.168.1.1", "192.168.2.2"],
        CONF_HOSTS_LIST: ["192.168.1.0/24", "192.168.2.0/24"],
        CONF_MAC_EXCLUDE: [],
        CONF_OPTIONS: DEFAULT_OPTIONS,
    }
    assert updated_entry.state is ConfigEntryState.LOADED


async def test_migrate_entry_fails_on_downgrade(hass: HomeAssistant) -> None:
    """Test that migration fails when user downgrades from a future version."""
    mock_entry = MockConfigEntry(
        unique_id="test_nmap_tracker",
        domain=DOMAIN,
        version=2,
        options={
            CONF_HOSTS: ["192.168.1.0/24"],
            CONF_HOME_INTERVAL: 3,
            CONF_OPTIONS: DEFAULT_OPTIONS,
            CONF_EXCLUDE: ["192.168.1.1"],
        },
        title="Nmap Test Tracker",
    )

    mock_entry.add_to_hass(hass)

    # Prevent the scanner from starting
    with patch(
        "homeassistant.components.nmap_tracker.NmapDeviceScanner._async_start_scanner",
        return_value=None,
    ):
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()

    # Check that entry is in migration error state
    updated_entry = hass.config_entries.async_get_entry(mock_entry.entry_id)
    assert updated_entry
    assert updated_entry.version == 2
    assert updated_entry.state is ConfigEntryState.MIGRATION_ERROR


async def test_scan_creates_entity(
    hass: HomeAssistant, entity_registry: er.EntityRegistry
) -> None:
    """Test that a host found by a scan becomes a device_tracker entity."""
    mac = "aa:bb:cc:dd:ee:ff"
    mock_entry = MockConfigEntry(
        domain=DOMAIN,
        version=1,
        minor_version=2,
        options={
            CONF_HOSTS_LIST: ["192.168.1.0/24"],
            CONF_HOSTS_EXCLUDE: [],
            CONF_MAC_EXCLUDE: [],
            CONF_HOME_INTERVAL: 0,
            CONF_OPTIONS: DEFAULT_OPTIONS,
        },
    )
    mock_entry.add_to_hass(hass)
    hass.set_state(CoreState.not_running)

    # Mock only the nmap binary; the scanner, dispatcher and entity platform run for real
    with patch("homeassistant.components.nmap_tracker.PortScanner") as mock_scanner_cls:
        mock_scanner_cls.return_value.scan.return_value = {
            "scan": {
                "192.168.1.10": {
                    "status": {"state": "up", "reason": "arp-response"},
                    "addresses": {"ipv4": "192.168.1.10", "mac": mac.upper()},
                    "hostnames": [{"name": "printer.local", "type": "PTR"}],
                    "vendor": {},
                }
            }
        }
        assert await hass.config_entries.async_setup(mock_entry.entry_id)
        await hass.async_block_till_done()
        hass.bus.async_fire("homeassistant_started")
        await hass.async_block_till_done()

    entity_id = entity_registry.async_get_entity_id("device_tracker", DOMAIN, mac)
    assert entity_id is not None


async def test_scan_button_updates_last_scanned(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test that pressing Scan now updates the Last scanned sensor."""
    mock_entry = MockConfigEntry(
        domain=DOMAIN,
        version=1,
        minor_version=2,
        options={
            CONF_HOSTS_LIST: ["192.168.1.0/24"],
            CONF_HOSTS_EXCLUDE: [],
            CONF_MAC_EXCLUDE: [],
            CONF_HOME_INTERVAL: 0,
            CONF_OPTIONS: DEFAULT_OPTIONS,
        },
    )
    mock_entry.add_to_hass(hass)
    hass.set_state(CoreState.not_running)  # no automatic scan
    freezer.move_to("2026-11-16 12:00:00+00:00")

    # Mock only the nmap binary; button, scanner, dispatcher and sensor run for real
    with patch("homeassistant.components.nmap_tracker.PortScanner") as mock_cls:
        mock_cls.return_value.scan.return_value = {"scan": {}}
        assert await hass.config_entries.async_setup(mock_entry.entry_id)
        await hass.async_block_till_done()

        sensor_id = entity_registry.async_get_entity_id(
            "sensor", DOMAIN, f"{mock_entry.entry_id}_last_scan"
        )
        button_id = entity_registry.async_get_entity_id(
            "button", DOMAIN, f"{mock_entry.entry_id}_scan"
        )
        assert hass.states.get(sensor_id).state == "unknown"

        await hass.services.async_call(
            "button", "press", {"entity_id": button_id}, blocking=True
        )
        await hass.async_block_till_done()

    assert hass.states.get(sensor_id).state == "2026-11-16T12:00:00+00:00"


async def test_failed_scan_keeps_previous_result(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A failed scan keeps Last scanned and does not mark devices not_home."""
    mac = "aa:bb:cc:dd:ee:ff"
    # Device trackers stay disabled until the MAC belongs to a device.
    known_device = MockConfigEntry(domain="something_else")
    known_device.add_to_hass(hass)
    device_registry.async_get_or_create(
        config_entry_id=known_device.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, mac)},
    )
    mock_entry = MockConfigEntry(
        domain=DOMAIN,
        version=1,
        minor_version=2,
        options={
            CONF_HOSTS_LIST: ["192.168.1.0/24"],
            CONF_HOSTS_EXCLUDE: [],
            CONF_MAC_EXCLUDE: [],
            CONF_HOME_INTERVAL: 0,
            CONF_OPTIONS: DEFAULT_OPTIONS,
        },
    )
    mock_entry.add_to_hass(hass)
    hass.set_state(CoreState.not_running)
    freezer.move_to("2026-11-16 12:00:00+00:00")

    with patch("homeassistant.components.nmap_tracker.PortScanner") as mock_cls:
        mock_cls.return_value.scan.return_value = {
            "scan": {
                "192.168.1.10": {
                    "status": {"state": "up", "reason": "arp-response"},
                    "addresses": {"ipv4": "192.168.1.10", "mac": mac.upper()},
                    "hostnames": [{"name": "phone.local", "type": "PTR"}],
                    "vendor": {mac.upper(): "Test Vendor"},
                }
            }
        }
        assert await hass.config_entries.async_setup(mock_entry.entry_id)
        await hass.async_block_till_done()

        sensor_id = entity_registry.async_get_entity_id(
            "sensor", DOMAIN, f"{mock_entry.entry_id}_last_scan"
        )
        button_id = entity_registry.async_get_entity_id(
            "button", DOMAIN, f"{mock_entry.entry_id}_scan"
        )
        await hass.services.async_call(
            "button", "press", {"entity_id": button_id}, blocking=True
        )
        await hass.async_block_till_done()

        device_id = entity_registry.async_get_entity_id("device_tracker", DOMAIN, mac)
        assert hass.states.get(sensor_id).state == "2026-11-16T12:00:00+00:00"
        assert hass.states.get(device_id).state == STATE_HOME

        freezer.move_to("2026-11-16 12:00:30+00:00")
        mock_cls.return_value.scan.side_effect = PortScannerError("Nmap failed to run")
        with caplog.at_level(
            logging.ERROR, logger="homeassistant.components.nmap_tracker"
        ):
            await hass.services.async_call(
                "button", "press", {"entity_id": button_id}, blocking=True
            )
            await hass.async_block_till_done()

        # Failure: nothing changes
        assert hass.states.get(sensor_id).state == "2026-11-16T12:00:00+00:00"
        assert hass.states.get(device_id).state == STATE_HOME
        assert "Nmap scanning failed: 'Nmap failed to run'" in caplog.text

        # Recovery: the next scan succeeds again
        mock_cls.return_value.scan.side_effect = None
        freezer.move_to("2026-11-16 12:01:00+00:00")
        await hass.services.async_call(
            "button", "press", {"entity_id": button_id}, blocking=True
        )
        await hass.async_block_till_done()

    assert hass.states.get(sensor_id).state == "2026-11-16T12:01:00+00:00"
    assert hass.states.get(device_id).state == STATE_HOME


async def test_scan_now_presses_wait_for_running_scan(
    hass: HomeAssistant, entity_registry: er.EntityRegistry
) -> None:
    """Test Scan now pressed during a scheduled scan never runs nmap twice at once.

    QS2 / NFR2: presses wait behind the scanner lock instead of starting
    a second nmap process for the same entry.
    """
    counter_lock = threading.Lock()
    scheduled_scan_started = threading.Event()
    release_scheduled_scan = threading.Event()
    running = 0
    max_running = 0
    calls = 0

    def slow_scan(**kwargs: Any) -> dict[str, Any]:
        """Fake nmap scan that records how many scans overlap."""
        nonlocal running, max_running, calls
        with counter_lock:
            running += 1
            calls += 1
            call_number = calls
            max_running = max(max_running, running)
        if call_number == 1:
            # Hold the scheduled scan until the presses have been made
            scheduled_scan_started.set()
            release_scheduled_scan.wait(timeout=5)
        else:
            release_scheduled_scan.wait(timeout=0.05)
        with counter_lock:
            running -= 1
        return {"scan": {}}

    mock_entry = MockConfigEntry(
        domain=DOMAIN,
        version=1,
        minor_version=2,
        options={
            CONF_HOSTS_LIST: ["192.168.1.0/24"],
            CONF_HOSTS_EXCLUDE: [],
            CONF_MAC_EXCLUDE: [],
            CONF_HOME_INTERVAL: 0,
            CONF_OPTIONS: DEFAULT_OPTIONS,
        },
    )
    mock_entry.add_to_hass(hass)
    hass.set_state(CoreState.not_running)

    with patch("homeassistant.components.nmap_tracker.PortScanner") as mock_cls:
        mock_cls.return_value.scan.side_effect = slow_scan
        assert await hass.config_entries.async_setup(mock_entry.entry_id)
        await hass.async_block_till_done()
        sensor_id = entity_registry.async_get_entity_id(
            "sensor", DOMAIN, f"{mock_entry.entry_id}_last_scan"
        )
        button_id = entity_registry.async_get_entity_id(
            "button", DOMAIN, f"{mock_entry.entry_id}_scan"
        )

        # Start the scheduled scan and wait until nmap is running
        hass.bus.async_fire("homeassistant_started")
        assert await hass.async_add_executor_job(scheduled_scan_started.wait, 5)

        # Press Scan now three times quickly while that scan is running
        presses = [
            hass.async_create_task(
                hass.services.async_call(
                    "button", "press", {"entity_id": button_id}, blocking=True
                )
            )
            for _ in range(3)
        ]
        await asyncio.sleep(0.2)

        # The presses are waiting: still only the scheduled scan has run
        assert calls == 1
        assert hass.states.get(sensor_id).state == "unknown"

        release_scheduled_scan.set()
        await asyncio.gather(*presses)  # no error reaches the user
        await hass.async_block_till_done()

    assert max_running == 1
    assert calls == 4  # scheduled scan + one scan per press, one after another
    assert hass.states.get(sensor_id).state != "unknown"
