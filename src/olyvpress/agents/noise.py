"""Noise trader generating random and retail-style order flow."""

import random

from olyvpress.book import OrderType, Side
from olyvpress.sim.types import (
    AgentAction,
    AgentView,
    CancelOrderAction,
    SubmitOrderAction,
)


class NoiseTrader:
    """Random/retail noise trader using its own seeded RNG stream."""

    def __init__(
        self,
        agent_id: str,
        rng: random.Random,
        reference_price: int = 100,
        max_quantity: int = 5,
        market_order_prob: float = 0.2,
        cancel_prob: float = 0.2,
        offset_ticks: int = 3,
    ) -> None:
        if not agent_id.strip():
            raise ValueError("agent_id must be non-empty")
        if reference_price < 1:
            raise ValueError("reference_price must be >= 1")
        if max_quantity < 1:
            raise ValueError("max_quantity must be >= 1")
        self._agent_id = agent_id
        self._rng = rng
        self._reference_price = reference_price
        self._max_quantity = max_quantity
        self._market_order_prob = market_order_prob
        self._cancel_prob = cancel_prob
        self._offset_ticks = offset_ticks
        self._next_seq = 1

    @property
    def agent_id(self) -> str:
        return self._agent_id

    def on_wake(self, view: AgentView) -> tuple[AgentAction, ...]:
        if view.own_orders and self._rng.random() < self._cancel_prob:
            target = self._rng.choice(view.own_orders)
            return (CancelOrderAction(order_id=target.order_id),)

        side = Side.BUY if self._rng.random() < 0.5 else Side.SELL
        quantity = self._rng.randint(1, self._max_quantity)
        order_id = f"{self._agent_id}:{self._next_seq}"
        self._next_seq += 1

        if self._rng.random() < self._market_order_prob:
            return (
                SubmitOrderAction(
                    order_id=order_id,
                    side=side,
                    order_type=OrderType.MARKET,
                    quantity=quantity,
                ),
            )

        anchor = self._anchor_price(view, side)
        offset = self._rng.randint(-self._offset_ticks, self._offset_ticks)
        price = max(1, anchor + offset)
        return (
            SubmitOrderAction(
                order_id=order_id,
                side=side,
                order_type=OrderType.LIMIT,
                quantity=quantity,
                price=price,
            ),
        )

    def _anchor_price(self, view: AgentView, side: Side) -> int:
        md = view.market_data
        if side == Side.BUY:
            if md.best_bid is not None:
                return md.best_bid
            if md.best_ask is not None:
                return md.best_ask
        else:
            if md.best_ask is not None:
                return md.best_ask
            if md.best_bid is not None:
                return md.best_bid
        return self._reference_price
