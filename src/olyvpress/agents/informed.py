"""Informed trader acting on a noisy fundamental value signal."""

from olyvpress.book import OrderType, Side
from olyvpress.sim.types import AgentAction, AgentView, SubmitOrderAction


class InformedTrader:
    """Trader that compares a noisy fundamental signal to delayed quotes."""

    def __init__(
        self,
        agent_id: str,
        edge_ticks: int = 1,
        quantity: int = 3,
    ) -> None:
        if not agent_id.strip():
            raise ValueError("agent_id must be non-empty")
        if edge_ticks < 0:
            raise ValueError("edge_ticks must be >= 0")
        if quantity < 1:
            raise ValueError("quantity must be >= 1")
        self._agent_id = agent_id
        self._edge_ticks = edge_ticks
        self._quantity = quantity
        self._next_seq = 1

    @property
    def agent_id(self) -> str:
        return self._agent_id

    def on_wake(self, view: AgentView) -> tuple[AgentAction, ...]:
        signal = view.fundamental_signal
        if signal is None:
            return ()

        md = view.market_data
        if md.best_ask is not None and signal >= md.best_ask + self._edge_ticks:
            order_id = f"{self._agent_id}:{self._next_seq}"
            self._next_seq += 1
            return (
                SubmitOrderAction(
                    order_id=order_id,
                    side=Side.BUY,
                    order_type=OrderType.LIMIT,
                    quantity=self._quantity,
                    price=md.best_ask,
                ),
            )

        if md.best_bid is not None and signal <= md.best_bid - self._edge_ticks:
            order_id = f"{self._agent_id}:{self._next_seq}"
            self._next_seq += 1
            return (
                SubmitOrderAction(
                    order_id=order_id,
                    side=Side.SELL,
                    order_type=OrderType.LIMIT,
                    quantity=self._quantity,
                    price=md.best_bid,
                ),
            )

        return ()
