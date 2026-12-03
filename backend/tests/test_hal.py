"""T-01-03 acceptance tests: MockAdc matches AdcMcp3008 interface."""

import pytest
from hal.mock_adc import MockAdc


def test_default_values_are_midrange() -> None:
    adc = MockAdc()
    for ch in range(8):
        assert adc.read_channel(ch) == 512


def test_constructor_sets_values() -> None:
    adc = MockAdc({0: 0, 1: 1023, 2: 300})
    assert adc.read_channel(0) == 0
    assert adc.read_channel(1) == 1023
    assert adc.read_channel(2) == 300
    # Unset channels stay at default
    assert adc.read_channel(3) == 512


def test_set_channel_updates_value() -> None:
    adc = MockAdc()
    adc.set_channel(0, 100)
    assert adc.read_channel(0) == 100
    adc.set_channel(0, 999)
    assert adc.read_channel(0) == 999


def test_read_channel_boundaries() -> None:
    adc = MockAdc()
    adc.set_channel(0, 0)
    assert adc.read_channel(0) == 0
    adc.set_channel(7, 1023)
    assert adc.read_channel(7) == 1023


def test_invalid_channel_raises() -> None:
    adc = MockAdc()
    with pytest.raises(ValueError):
        adc.read_channel(-1)
    with pytest.raises(ValueError):
        adc.read_channel(8)


def test_invalid_value_raises() -> None:
    adc = MockAdc()
    with pytest.raises(ValueError):
        adc.set_channel(0, -1)
    with pytest.raises(ValueError):
        adc.set_channel(0, 1024)


def test_context_manager() -> None:
    with MockAdc({0: 42}) as adc:
        assert adc.read_channel(0) == 42


def test_all_eight_channels_independent() -> None:
    adc = MockAdc({ch: ch * 100 for ch in range(8)})
    for ch in range(8):
        assert adc.read_channel(ch) == ch * 100
