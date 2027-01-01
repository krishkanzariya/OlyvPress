"""Hidden integer-tick fundamental value process with regimes."""

import random

from olyvpress.sim.types import FundamentalConfig, Regime


class FundamentalProcess:
    """Deterministic hidden fundamental value process."""

    def __init__(self, config: FundamentalConfig, rng: random.Random) -> None:
        self._config = config
        self._rng = rng
        self._value: int = config.initial_value

    @property
    def value(self) -> int:
        """Return the current fundamental value in integer ticks."""
        return self._value

    def current_regime(self, time: int) -> Regime:
        """Return the active regime at virtual timestamp `time`."""
        for window in self._config.windows:
            if window.start_time <= time < window.end_time:
                return window.regime
        return self._config.default_regime

    def step(self, time: int) -> int:
        """Advance fundamental value by one step at `time`, clamped to >= 1."""
        regime = self.current_regime(time)
        params = self._config.regimes[regime]
        delta = round(self._rng.gauss(0.0, params.step_std_ticks))
        if params.shock_ticks > 0 and self._rng.random() < params.shock_prob:
            direction = 1 if self._rng.random() < params.shock_up_prob else -1
            delta += direction * params.shock_ticks
        self._value = max(1, self._value + delta)
        return self._value
