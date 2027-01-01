"""Public types and validated configuration objects for M2 simulation."""

from dataclasses import dataclass
from enum import StrEnum

from olyvpress.book import MarketDataSnapshot, Order, OrderType, Side


def _is_non_neg_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _is_pos_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


class Regime(StrEnum):
    CALM = "CALM"
    VOLATILE = "VOLATILE"
    SHOCK = "SHOCK"


class SimEventKind(StrEnum):
    FUNDAMENTAL_STEP = "FUNDAMENTAL_STEP"
    AGENT_WAKE = "AGENT_WAKE"
    EXCHANGE_SUBMIT = "EXCHANGE_SUBMIT"
    EXCHANGE_MODIFY = "EXCHANGE_MODIFY"
    EXCHANGE_CANCEL = "EXCHANGE_CANCEL"


@dataclass(frozen=True, slots=True)
class LatencyConfig:
    order_latency: int = 0
    market_data_latency: int = 0

    def __post_init__(self) -> None:
        if not _is_non_neg_int(self.order_latency):
            raise ValueError("order_latency must be a non-negative integer")
        if not _is_non_neg_int(self.market_data_latency):
            raise ValueError("market_data_latency must be a non-negative integer")


@dataclass(frozen=True, slots=True)
class RegimeParams:
    step_std_ticks: float
    shock_prob: float = 0.0
    shock_ticks: int = 0
    shock_up_prob: float = 0.5

    def __post_init__(self) -> None:
        if self.step_std_ticks < 0.0:
            raise ValueError("step_std_ticks must be >= 0.0")
        if not (0.0 <= self.shock_prob <= 1.0):
            raise ValueError("shock_prob must be in [0.0, 1.0]")
        if not _is_non_neg_int(self.shock_ticks):
            raise ValueError("shock_ticks must be a non-negative integer")
        if not (0.0 <= self.shock_up_prob <= 1.0):
            raise ValueError("shock_up_prob must be in [0.0, 1.0]")


@dataclass(frozen=True, slots=True)
class RegimeWindow:
    start_time: int
    end_time: int
    regime: Regime

    def __post_init__(self) -> None:
        if not _is_non_neg_int(self.start_time):
            raise ValueError("start_time must be a non-negative integer")
        if not _is_pos_int(self.end_time) or self.start_time >= self.end_time:
            raise ValueError("end_time must be > start_time")
        if not isinstance(self.regime, Regime):
            raise ValueError("regime must be a Regime")


@dataclass(frozen=True, slots=True)
class FundamentalConfig:
    initial_value: int
    step_interval: int
    regimes: dict[Regime, RegimeParams]
    windows: tuple[RegimeWindow, ...] = ()
    default_regime: Regime = Regime.CALM

    def __post_init__(self) -> None:
        if not _is_pos_int(self.initial_value):
            raise ValueError("initial_value must be a positive integer")
        if not _is_pos_int(self.step_interval):
            raise ValueError("step_interval must be a positive integer")
        if self.default_regime not in self.regimes:
            raise ValueError("default_regime must be present in regimes")
        sorted_windows = sorted(self.windows, key=lambda w: w.start_time)
        for idx, window in enumerate(sorted_windows):
            if window.regime not in self.regimes:
                raise ValueError(f"Regime {window.regime} missing from regimes")
            if idx > 0 and sorted_windows[idx - 1].end_time > window.start_time:
                raise ValueError("RegimeWindow intervals must not overlap")


@dataclass(frozen=True, slots=True)
class SimulationConfig:
    duration: int
    latency: LatencyConfig
    fundamental: FundamentalConfig
    seed: int

    def __post_init__(self) -> None:
        if not _is_non_neg_int(self.duration):
            raise ValueError("duration must be a non-negative integer")
        if isinstance(self.seed, bool) or not isinstance(self.seed, int):
            raise ValueError("seed must be an integer")


@dataclass(frozen=True, slots=True)
class SubmitOrderAction:
    order_id: str
    side: Side
    order_type: OrderType
    quantity: int
    price: int | None = None


@dataclass(frozen=True, slots=True)
class ModifyOrderAction:
    order_id: str
    quantity: int | None = None
    price: int | None = None


@dataclass(frozen=True, slots=True)
class CancelOrderAction:
    order_id: str


AgentAction = SubmitOrderAction | ModifyOrderAction | CancelOrderAction


@dataclass(frozen=True, slots=True)
class AgentView:
    time: int
    market_data: MarketDataSnapshot
    own_orders: tuple[Order, ...]
    fundamental_signal: int | None = None


@dataclass(frozen=True, slots=True)
class FundamentalStepPayload:
    regime: Regime
    value: int


@dataclass(frozen=True, slots=True)
class AgentWakePayload:
    action_count: int
    snapshot_time: int
    snapshot_version: int


@dataclass(frozen=True, slots=True)
class OrderActionPayload:
    order_id: str
    status: str


SimPayload = FundamentalStepPayload | AgentWakePayload | OrderActionPayload


@dataclass(frozen=True, slots=True)
class SimLogEntry:
    time: int
    sequence: int
    kind: SimEventKind
    actor_id: str | None
    payload: SimPayload
