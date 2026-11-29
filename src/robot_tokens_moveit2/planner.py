"""Score motion plans by motion, duration, and energy token cost."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable, Optional, Sequence

from robot_tokens import SpendDenied, Wallet, format_amount
from robot_tokens.amount import ZERO, AmountLike, to_non_negative
from robot_tokens.prices import PriceList


@dataclass(frozen=True)
class MotionPlan:
    """A planned motion, described without MoveIt message types."""

    name: str
    path_length_m: AmountLike = 0
    duration_s: AmountLike = 0
    energy_j: AmountLike = 0


@dataclass(frozen=True)
class PlanCost:
    plan: MotionPlan
    motion: Decimal
    compute: Decimal
    energy: Decimal
    total: Decimal
    affordable: Optional[bool] = None

    def to_dict(self) -> dict:
        return {
            "name": self.plan.name,
            "motion": format_amount(self.motion),
            "compute": format_amount(self.compute),
            "energy": format_amount(self.energy),
            "total": format_amount(self.total),
            "affordable": self.affordable,
        }


class TokenPlanCost:
    """Cost and rank motion plans using the robot-tokens price list.

    Default goods: path length as ``motion``, duration as ``compute``, and
    joules as ``energy``. Tests and planners can run without MoveIt or ROS.
    """

    def __init__(
        self,
        prices: Optional[PriceList] = None,
        *,
        wallet: Optional[Wallet] = None,
        motion_good: str = "motion",
        compute_good: str = "compute",
        energy_good: str = "energy",
    ) -> None:
        self.wallet = wallet
        self.prices = prices if prices is not None else (
            wallet.prices if wallet is not None else PriceList.default()
        )
        self.motion_good = motion_good
        self.compute_good = compute_good
        self.energy_good = energy_good

    def breakdown(self, plan: MotionPlan, *, wallet: Optional[Wallet] = None) -> PlanCost:
        path_m = to_non_negative(plan.path_length_m, what="path_length_m")
        duration = to_non_negative(plan.duration_s, what="duration_s")
        joules = to_non_negative(plan.energy_j, what="energy_j")
        motion = self.prices.quote(self.motion_good, path_m)
        compute = self.prices.quote(self.compute_good, duration)
        energy = self.prices.quote(self.energy_good, joules)
        total = motion + compute + energy
        holder = wallet if wallet is not None else self.wallet
        affordable = None if holder is None else holder.remaining_budget() >= total
        return PlanCost(
            plan=plan,
            motion=motion,
            compute=compute,
            energy=energy,
            total=total,
            affordable=affordable,
        )

    def cost(self, plan: MotionPlan) -> Decimal:
        return self.breakdown(plan).total

    def rank(
        self, plans: Iterable[MotionPlan], *, wallet: Optional[Wallet] = None
    ) -> tuple[PlanCost, ...]:
        priced = [self.breakdown(plan, wallet=wallet) for plan in plans]
        priced.sort(key=lambda item: (item.total, item.plan.name))
        return tuple(priced)

    def cheapest_affordable(
        self, plans: Sequence[MotionPlan], *, wallet: Optional[Wallet] = None
    ) -> Optional[PlanCost]:
        holder = wallet if wallet is not None else self.wallet
        for item in self.rank(plans, wallet=holder):
            if item.affordable:
                return item
        return None

    def pick(self, plans: Sequence[MotionPlan], *, wallet: Optional[Wallet] = None) -> PlanCost:
        chosen = self.cheapest_affordable(plans, wallet=wallet)
        if chosen is not None:
            return chosen
        holder = wallet if wallet is not None else self.wallet
        ranked = self.rank(plans, wallet=holder)
        if not ranked:
            raise SpendDenied("no motion plans to pick", code="no_actions")
        cheapest = ranked[0]
        raise SpendDenied(
            f"no affordable motion plan; cheapest {cheapest.plan.name!r} "
            f"costs {format_amount(cheapest.total)} tokens",
            code="unaffordable",
            cost=format_amount(cheapest.total),
            balance=None if holder is None else format_amount(holder.balance),
            remaining_budget=(
                None if holder is None else format_amount(holder.remaining_budget())
            ),
        )

    def spend(
        self, plan: MotionPlan, *, wallet: Optional[Wallet] = None, reason: str = ""
    ) -> Decimal:
        holder = wallet if wallet is not None else self.wallet
        if holder is None:
            raise SpendDenied("no wallet to spend from", code="no_wallet")
        priced = self.breakdown(plan, wallet=holder)
        if priced.total <= ZERO:
            return ZERO
        # Spend the total as motion if it is the only non-zero component, otherwise
        # debit each contributing good separately so the ledger stays specific.
        total = ZERO
        if priced.motion > ZERO:
            total += holder.spend(
                self.motion_good,
                to_non_negative(plan.path_length_m, what="path_length_m"),
                prices=self.prices,
                reason=reason or plan.name,
            )
        if priced.compute > ZERO:
            total += holder.spend(
                self.compute_good,
                to_non_negative(plan.duration_s, what="duration_s"),
                prices=self.prices,
                reason=reason or plan.name,
            )
        if priced.energy > ZERO:
            total += holder.spend(
                self.energy_good,
                to_non_negative(plan.energy_j, what="energy_j"),
                prices=self.prices,
                reason=reason or plan.name,
            )
        return total
