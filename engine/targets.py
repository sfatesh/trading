"""ATR-based target, stop-loss and risk/reward calculation."""

from __future__ import annotations

from dataclasses import dataclass

from config.settings import settings


@dataclass(frozen=True)
class TargetPlan:
    """A complete risk plan derived from entry price and ATR."""

    entry: float
    stop_loss: float
    target_1: float
    target_2: float
    target_3: float
    risk: float
    reward: float           # reward to Target 1 (the conservative target)
    risk_reward: float      # reward / risk, e.g. 2.0
    risk_reward_label: str  # e.g. "1:2.0"

    @property
    def meets_min_risk_reward(self) -> bool:
        return self.risk_reward >= settings.min_risk_reward

    def as_dict(self) -> dict:
        return {
            "entry": round(self.entry, 2),
            "stop_loss": round(self.stop_loss, 2),
            "target_1": round(self.target_1, 2),
            "target_2": round(self.target_2, 2),
            "target_3": round(self.target_3, 2),
            "risk": round(self.risk, 2),
            "reward": round(self.reward, 2),
            "risk_reward": round(self.risk_reward, 2),
            "risk_reward_label": self.risk_reward_label,
        }


def build_target_plan(entry: float, atr: float) -> TargetPlan:
    """Build an ATR-based long-side target plan.

    Stop Loss = Entry - 1 ATR
    Target 1  = Entry + 2 ATR
    Target 2  = Entry + 3 ATR
    Target 3  = Entry + 5 ATR
    """
    if entry <= 0:
        raise ValueError("Entry price must be positive")
    if atr <= 0:
        raise ValueError("ATR must be positive to build a target plan")

    stop_loss = entry - atr
    target_1 = entry + 2 * atr
    target_2 = entry + 3 * atr
    target_3 = entry + 5 * atr

    risk = entry - stop_loss          # == atr
    reward = target_1 - entry         # == 2 * atr
    risk_reward = reward / risk if risk > 0 else 0.0
    label = f"1:{risk_reward:.1f}"

    return TargetPlan(
        entry=entry,
        stop_loss=stop_loss,
        target_1=target_1,
        target_2=target_2,
        target_3=target_3,
        risk=risk,
        reward=reward,
        risk_reward=risk_reward,
        risk_reward_label=label,
    )
