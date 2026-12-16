"""Deterministic pre-screen over the candle archive.

The scout LLM only annotates this shortlist; it cannot add or drop pairs. The
same market snapshot therefore yields the same candidate set on every run.

Rules (all must pass to become a candidate):
- archive age <= 25 hours (the archive task runs daily; a cycle refreshes first)
- ATR(1h) > 0
- |24h change| >= 1%
- 24h range >= 1.5x ATR(1h)
- volume > 0

Side is long for a positive 24h change, short for a negative one. The 1h
regime label (trend_up / trend_down / range) rides along as context for the
scout and technician; it does not change the side.
"""

from __future__ import annotations

from dataclasses import dataclass

from .market import snapshot

MIN_ABS_CHANGE = 0.01
MIN_RANGE_ATR = 1.5
MAX_ARCHIVE_AGE_MIN = 1500.0


@dataclass(frozen=True)
class ScreenResult:
    pair: str
    side: str | None
    score: float
    thesis: str
    invalidation: str
    reason: str | None
    regime: str = "unknown"

    @property
    def is_candidate(self) -> bool:
        return self.reason is None and self.side is not None

    def as_candidate(self) -> dict:
        return {
            "pair": self.pair,
            "side": self.side,
            "score": self.score,
            "regime": self.regime,
            "thesis": self.thesis,
            "invalidation": self.invalidation,
        }

    def as_passed(self) -> dict:
        return {"pair": self.pair, "reason": self.reason or "no edge"}


def screen_snapshot(snap: dict) -> ScreenResult:
    pair = str(snap.get("pair") or "?")
    if "error" in snap:
        return ScreenResult(pair, None, 0.0, "", "", str(snap["error"]))

    last = float(snap.get("last") or 0.0)
    change = float(snap.get("change") or 0.0)
    high = float(snap.get("high") or 0.0)
    low = float(snap.get("low") or 0.0)
    volume = float(snap.get("volume") or 0.0)
    atr = float(snap.get("atr") or 0.0)
    age = float(snap.get("age_min") or 0.0)
    regime = str(snap.get("regime") or "unknown")

    if age > MAX_ARCHIVE_AGE_MIN:
        return ScreenResult(pair, None, 0.0, "", "", f"stale archive ({age:.0f}m old)")
    if atr <= 0:
        return ScreenResult(pair, None, 0.0, "", "", "no ATR available")
    if abs(change) < MIN_ABS_CHANGE:
        return ScreenResult(
            pair, None, 0.0, "", "",
            f"24h change {change:+.2%} below the {MIN_ABS_CHANGE:.0%} screen",
        )
    range_atr = (high - low) / atr
    if range_atr < MIN_RANGE_ATR:
        return ScreenResult(
            pair, None, 0.0, "", "",
            f"24h range {range_atr:.1f}x ATR below the {MIN_RANGE_ATR:.1f}x screen",
        )
    if volume <= 0:
        return ScreenResult(pair, None, 0.0, "", "", "no volume")

    side = "long" if change > 0 else "short"
    score = 0.5 * min(1.0, abs(change) / 0.05) + 0.5 * min(1.0, range_atr / 4.0)
    mid = (high + low) / 2
    thesis = (
        f"{change:+.2%} over 24h on a {range_atr:.1f}x ATR range, "
        f"last {last:.6g} in a {low:.6g}-{high:.6g} range, regime {regime}"
    )
    if side == "long":
        invalidation = f"1h close below the 24h mid {mid:.6g}"
    else:
        invalidation = f"1h close above the 24h mid {mid:.6g}"
    return ScreenResult(pair, side, round(score, 4), thesis, invalidation, None, regime)


def screen_pairs(pairs: list[str]) -> dict:
    """Run the screen over pairs. Returns candidates (ranked) and passed."""
    results = [screen_snapshot(snapshot(pair)) for pair in pairs]
    candidates = sorted(
        (r.as_candidate() for r in results if r.is_candidate),
        key=lambda item: item["score"],
        reverse=True,
    )
    passed = [r.as_passed() for r in results if not r.is_candidate]
    return {"candidates": candidates, "passed": passed}
