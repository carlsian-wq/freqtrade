"""Thin wrapper around the Freqtrade REST API for the desk brain."""

from __future__ import annotations

from freqtrade_client import FtRestClient


class FreqtradeAPI:
    def __init__(self, url: str, username: str, password: str):
        self._client = FtRestClient(url.rstrip("/"), username, password)

    def ping(self):
        return self._client.ping()

    def balance(self) -> dict:
        return self._client.balance()

    def open_trades(self) -> list[dict]:
        return self._client.status()

    def trades(self, limit: int | None = None, order_by_id: bool = True) -> dict:
        # order_by_id True is ascending trade id, so a limit returns the oldest
        # rows. Pass False for the most recently closed trades.
        return self._client.trades(limit=limit, order_by_id=order_by_id)

    def profit(self) -> dict:
        return self._client.profit()

    def candles(self, pair: str, timeframe: str = "1h", limit: int = 25) -> dict:
        """OHLCV rows for a pair from the running bot (no extra market client)."""
        return self._client.pair_candles(pair, timeframe, limit=limit)

    def forceenter(
        self,
        pair: str,
        side: str,
        stake_amount: float,
        leverage: float,
        entry_tag: str,
    ):
        return self._client.forceenter(
            pair,
            side,
            stake_amount=stake_amount,
            leverage=leverage,
            enter_tag=entry_tag,
        )

    def forceexit(self, trade_id: int):
        return self._client.forceexit(trade_id)

    @staticmethod
    def equity(balance: dict) -> float:
        """Total account equity in the stake currency from a /balance reply."""
        for key in ("total", "value", "equity"):
            try:
                value = float(balance.get(key))
            except (AttributeError, TypeError, ValueError):
                continue
            if value > 0:
                return value
        return 0.0

    @staticmethod
    def open_margin(trades: list[dict]) -> float:
        """Sum of collateral locked in open trades."""
        total = 0.0
        for trade in trades or []:
            try:
                total += float(trade.get("stake_amount") or 0)
            except (TypeError, ValueError):
                continue
        return total
