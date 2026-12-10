import random

class MockADC:
    """A mock ADC class. It simulates the purpose of `AnalogIn`.
    For now it only returns randomly generated `value` and `voltage`
    """
    def __init__(self, pin: int, min: float, max: float, error_prob: float=0) -> None:
        """initiazlizes MockADC

        Args:
                pin (int): pin in which the reading is taken (can be anything)
                min (float): min of `value` of sensor reading
                max (float): max of `value` of sensor reading
                error_prob (float): probability of returning error value
        """
        self._pin_setting = pin
        self._min = min
        self._max = max
        self.error_prob = error_prob
    
    @property
    def value(self) -> int:
        if (random.random() > self.error_prob):
            return random.randint(int(self._min), int(self._max))
        else:
            return random.randint(int(self._max), int(self._max * 2))

    @property
    def voltage(self) -> float:
        return float(self.value) / 1024 * 3.3
