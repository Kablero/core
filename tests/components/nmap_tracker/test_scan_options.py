"""Test scan flag construction and compatibility for PR #8."""

import pytest

from homeassistant.components.nmap_tracker import build_scan_options
from homeassistant.components.nmap_tracker.const import (
    CONF_HOST_TIMEOUT,
    CONF_OPTIONS,
    CONF_RESOLVE_HOSTNAMES,
    CONF_SCAN_SPEED,
)


@pytest.mark.parametrize(
    ("speed", "timeout", "resolve_hostnames", "expected"),
    [
        pytest.param(
            "normal",
            10,
            False,
            "-n -sn -PR -T3 --min-rate 10 --host-timeout 10s",
            id="normal-without-dns",
        ),
        pytest.param(
            "aggressive",
            5,
            True,
            "-sn -PR -T4 --min-rate 10 --host-timeout 5s",
            id="aggressive-with-dns",
        ),
        pytest.param(
            "insane",
            20,
            False,
            "-n -sn -PR -T5 --min-rate 10 --host-timeout 20s",
            id="insane-without-dns",
        ),
    ],
)
def test_ac3_structured_settings_build_scan_flags(
    speed: str, timeout: int, resolve_hostnames: bool, expected: str
) -> None:
    """Structured speed, timeout and DNS settings produce the expected flags."""
    assert (
        build_scan_options(
            {
                CONF_SCAN_SPEED: speed,
                CONF_HOST_TIMEOUT: timeout,
                CONF_RESOLVE_HOSTNAMES: resolve_hostnames,
                CONF_OPTIONS: "",
            }
        )
        == expected
    )


def test_ac4_existing_raw_scan_flags_are_preserved() -> None:
    """Entries without structured settings retain their raw flags exactly."""
    raw_options = "-sn  -T2 --host-timeout 17s --reason -v"

    assert build_scan_options({CONF_OPTIONS: raw_options}) == raw_options
