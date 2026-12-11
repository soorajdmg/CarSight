"""Minimal stub implementations of WarningManager and NavManager interfaces.

These stubs satisfy the interface that GattServer expects without requiring
the full alerting or navigation subsystems.

WarningManagerStub — always returns no active warnings.
NavManagerStub     — accepts nav instructions and fires plain Python callbacks
                     so the caller (main.py / AppUI) can react to nav writes
                     from Android without any Qt dependency in this module.
"""

from __future__ import annotations

from typing import Callable

from ble.codec import NavInstruction


class WarningManagerStub:
    """Always reports no active warnings.

    GattServer calls: wm.active_warnings() -> list
    Each item in the list must have .id (str) and .level (str) attributes.
    """

    def active_warnings(self) -> list:
        return []


class NavManagerStub:
    """Accepts nav instructions from Android and fires optional callbacks.

    GattServer calls:
        nm.apply(nav: NavInstruction)  — when Android writes a nav instruction
        nm.clear()                     — when BLE central disconnects

    Callbacks are injected from main.py after AppUI is constructed so that
    no Qt imports are needed here.
    """

    def __init__(
        self,
        on_nav_received: Callable[[NavInstruction], None] | None = None,
        on_nav_cleared: Callable[[], None] | None = None,
    ) -> None:
        self._on_nav_received = on_nav_received
        self._on_nav_cleared = on_nav_cleared
        self._current: NavInstruction | None = None

    def apply(self, nav: NavInstruction) -> None:
        """Store the instruction and notify the UI callback."""
        self._current = nav
        if self._on_nav_received is not None:
            self._on_nav_received(nav)

    def clear(self) -> None:
        """Clear current instruction and notify the UI callback."""
        self._current = None
        if self._on_nav_cleared is not None:
            self._on_nav_cleared()

    @property
    def current(self) -> NavInstruction | None:
        """The most recently received navigation instruction, or None."""
        return self._current
