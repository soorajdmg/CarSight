import random
from collections.abc import Callable
from noise import pnoise1

class MockADC:
    """A mock ADC class. It simulates the purpose of `AnalogIn`.
    For now it only returns randomly generated `value` and `voltage`
    """
    def __init__(
            self,
            pin: int,
            min: float,
            max: float,
            error_prob: float=0,
            value_fx: Callable[[], float] | None = None,
        ) -> None:
        """initiazlizes MockADC

        Args:
                pin (int): pin in which the reading is taken (can be anything)
                min (float): min of `value` of sensor reading
                max (float): max of `value` of sensor reading
                error_prob (float): probability of returning error value
                value_fx (Callable[[], int]): function that outputs sensor's value.
                    no final check will be done on the output, it will be returned as such.
        """
        self._pin_setting = pin
        self._min = min
        self._max = max
        self.error_prob = error_prob
        self._value_fx: Callable[[], float] = value_fx if value_fx else self._default_random
        self._randseed = random.randint(0, 100)
    
    @property
    def value(self) -> float:
        return self._value_fx()

    def _default_random(self) -> int:
        val = (pnoise1(self._randseed, octaves=4, persistence=0.5, lacunarity=2.0, base=42) + 1)/2
        self._randseed = self._randseed + 0.01
        if (random.random() > self.error_prob):
            return val * (self._max - self._min) + self._min
        else:
            return val * (self._max*2 - self._max) + self._max