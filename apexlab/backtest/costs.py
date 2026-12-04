"""Indian equity delivery-segment transaction costs, as fractions of traded value."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class IndiaDeliveryCosts:
    """Delivery-segment rates as of Oct 2024; verify against current NSE/SEBI circulars before relying on them."""

    brokerage_pct: float = 0.0
    stt_pct: float = 0.001
    exchange_pct: float = 0.0000297
    sebi_pct: float = 0.000001
    stamp_buy_pct: float = 0.00015
    gst_pct: float = 0.18
    slippage_pct: float = 0.0005

    def rate(self, side: Literal["buy", "sell"]) -> float:
        if side not in ("buy", "sell"):
            raise ValueError(f"side must be 'buy' or 'sell', got {side!r}")
        fees = self.brokerage_pct + self.exchange_pct + self.sebi_pct
        total = fees + self.stt_pct + self.gst_pct * fees + self.slippage_pct
        return total + (self.stamp_buy_pct if side == "buy" else 0.0)


ZERO_COSTS = IndiaDeliveryCosts(0, 0, 0, 0, 0, 0, 0)
