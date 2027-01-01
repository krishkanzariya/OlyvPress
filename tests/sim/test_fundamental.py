import random

import pytest

from olyvpress.sim.fundamental import FundamentalProcess
from olyvpress.sim.rng import derive_seed
from olyvpress.sim.types import (
    FundamentalConfig,
    LatencyConfig,
    Regime,
    RegimeParams,
    RegimeWindow,
    SimulationConfig,
)


def _base_regimes() -> dict[Regime, RegimeParams]:
    return {
        Regime.CALM: RegimeParams(step_std_ticks=1.0),
        Regime.VOLATILE: RegimeParams(step_std_ticks=3.0),
        Regime.SHOCK: RegimeParams(
            step_std_ticks=1.0, shock_prob=1.0, shock_ticks=20, shock_up_prob=0.0
        ),
    }


def test_derive_seed_is_deterministic_and_isolated() -> None:
    s1 = derive_seed(42, "fundamental")
    s2 = derive_seed(42, "fundamental")
    s3 = derive_seed(42, "agent:noise_1")
    s4 = derive_seed(43, "fundamental")

    assert s1 == s2
    assert s1 != s3
    assert s1 != s4
    assert isinstance(s1, int)


def test_config_validation_rejects_invalid_values() -> None:
    with pytest.raises(ValueError):
        LatencyConfig(order_latency=-1, market_data_latency=0)
    with pytest.raises(ValueError):
        LatencyConfig(order_latency=0, market_data_latency=-1)
    with pytest.raises(ValueError):
        RegimeParams(step_std_ticks=-0.5)
    with pytest.raises(ValueError):
        RegimeParams(step_std_ticks=1.0, shock_prob=1.5)
    with pytest.raises(ValueError):
        RegimeParams(step_std_ticks=1.0, shock_ticks=-1)
    with pytest.raises(ValueError):
        RegimeWindow(start_time=10, end_time=10, regime=Regime.CALM)
    with pytest.raises(ValueError):
        RegimeWindow(start_time=-1, end_time=5, regime=Regime.CALM)

    # Overlapping windows rejected
    with pytest.raises(ValueError):
        FundamentalConfig(
            initial_value=100,
            step_interval=10,
            regimes=_base_regimes(),
            windows=(
                RegimeWindow(0, 20, Regime.CALM),
                RegimeWindow(15, 30, Regime.VOLATILE),
            ),
        )

    # Invalid initial value / step_interval / missing regime params
    with pytest.raises(ValueError):
        FundamentalConfig(
            initial_value=0,
            step_interval=10,
            regimes=_base_regimes(),
            windows=(),
        )
    with pytest.raises(ValueError):
        FundamentalConfig(
            initial_value=100,
            step_interval=0,
            regimes=_base_regimes(),
            windows=(),
        )
    with pytest.raises(ValueError):
        SimulationConfig(
            duration=-1,
            latency=LatencyConfig(0, 0),
            fundamental=FundamentalConfig(
                initial_value=100,
                step_interval=10,
                regimes=_base_regimes(),
                windows=(),
            ),
            seed=1,
        )


def test_fundamental_regime_windows_and_lower_boundary() -> None:
    cfg = FundamentalConfig(
        initial_value=15,
        step_interval=10,
        regimes=_base_regimes(),
        windows=(
            RegimeWindow(0, 20, Regime.CALM),
            RegimeWindow(20, 40, Regime.SHOCK),
        ),
        default_regime=Regime.VOLATILE,
    )
    proc = FundamentalProcess(cfg, random.Random(derive_seed(7, "fundamental")))

    assert proc.current_regime(0) == Regime.CALM
    assert proc.current_regime(19) == Regime.CALM
    assert proc.current_regime(20) == Regime.SHOCK
    assert proc.current_regime(39) == Regime.SHOCK
    assert proc.current_regime(40) == Regime.VOLATILE

    # Negative shocks must clamp value at >= 1 tick
    v_20 = proc.step(20)
    v_30 = proc.step(30)
    assert isinstance(v_20, int)
    assert isinstance(v_30, int)
    assert v_20 >= 1
    assert v_30 == 1
