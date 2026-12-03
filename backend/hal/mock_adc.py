"""Mock ADC for use in unit tests and desktop development.

Same interface as AdcMcp3008.  Values are configured at construction or
set at runtime via set_channel().

Usage:
    from hal.mock_adc import MockAdc
    adc = MockAdc({0: 512, 1: 300})
    assert adc.read_channel(0) == 512
    adc.set_channel(0, 100)
    assert adc.read_channel(0) == 100
"""

from __future__ import annotations


class MockAdc:
    """Configurable mock with the same interface as AdcMcp3008."""

    def __init__(self, values: dict[int, int] | None = None) -> None:
        # Default all channels to mid-range (512)
        self._values: dict[int, int] = {ch: 512 for ch in range(8)}
        if values:
            for ch, val in values.items():
                self.set_channel(ch, val)

    def set_channel(self, channel: int, value: int) -> None:
        """Set the value returned by read_channel for a given channel."""
        if not 0 <= channel <= 7:
            raise ValueError(f"Channel must be 0–7, got {channel}")
        if not 0 <= value <= 1023:
            raise ValueError(f"ADC value must be 0–1023, got {value}")
        self._values[channel] = value

    def read_channel(self, channel: int) -> int:
        """Return configured ADC code (0–1023) for the channel."""
        if not 0 <= channel <= 7:
            raise ValueError(f"Channel must be 0–7, got {channel}")
        return self._values[channel]

    def close(self) -> None:
        pass

    def __enter__(self) -> "MockAdc":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
