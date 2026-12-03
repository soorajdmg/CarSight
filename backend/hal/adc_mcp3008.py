"""MCP3008 ADC driver via SPI.

Requires spidev (Raspberry Pi only).  For development/testing use mock_adc.py.

Usage:
    from hal.adc_mcp3008 import AdcMcp3008
    adc = AdcMcp3008()
    code = adc.read_channel(0)   # returns 0–1023
    adc.close()
"""

from __future__ import annotations

_SPI_BUS = 0
_SPI_DEVICE = 0
_SPI_SPEED_HZ = 1_000_000  # 1 MHz — within MCP3008 spec at 3.3 V


class AdcMcp3008:
    """Single-ended MCP3008 reader over hardware SPI."""

    def __init__(
        self,
        bus: int = _SPI_BUS,
        device: int = _SPI_DEVICE,
        speed_hz: int = _SPI_SPEED_HZ,
    ) -> None:
        import spidev  # noqa: PLC0415 — Pi-only import

        self._spi = spidev.SpiDev()
        self._spi.open(bus, device)
        self._spi.max_speed_hz = speed_hz
        self._spi.mode = 0b00

    def read_channel(self, channel: int) -> int:
        """Read a single-ended channel (0–7) and return 10-bit code 0–1023."""
        if not 0 <= channel <= 7:
            raise ValueError(f"Channel must be 0–7, got {channel}")
        # MCP3008 SPI protocol: start bit + single/diff + channel select
        # Byte 0: 0x01 (start)
        # Byte 1: 0x80 | (channel << 4)  for single-ended
        # Byte 2: 0x00 (don't care)
        cmd = [0x01, (0x08 | channel) << 4, 0x00]
        response = self._spi.xfer2(cmd)
        # Result is in lower 10 bits of bytes 1 and 2
        return ((response[1] & 0x03) << 8) | response[2]

    def close(self) -> None:
        """Release the SPI device."""
        self._spi.close()

    def __enter__(self) -> "AdcMcp3008":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
