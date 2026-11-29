from decimal import Decimal

import pytest
from robot_tokens import SpendDenied, Wallet

from robot_tokens_moveit2 import MotionPlan, TokenPlanCost


def test_cost_breakdown_and_rank():
    scorer = TokenPlanCost()
    short = MotionPlan("short", path_length_m=1, duration_s=1, energy_j=0)
    long = MotionPlan("long", path_length_m=5, duration_s=2, energy_j=3600)
    # short: motion 2 + compute 10 + energy 0 = 12
    # long:  motion 10 + compute 20 + energy 1 = 31
    assert scorer.cost(short) == Decimal(12)
    ranked = scorer.rank((long, short))
    assert [item.plan.name for item in ranked] == ["short", "long"]
    assert ranked[1].energy == Decimal(1)


def test_pick_and_spend_affordable_plan():
    wallet = Wallet(balance=20)
    scorer = TokenPlanCost(wallet=wallet)
    short = MotionPlan("short", path_length_m=1, duration_s=1)
    long = MotionPlan("long", path_length_m=5, duration_s=2)
    chosen = scorer.pick((long, short))
    assert chosen.plan.name == "short"
    spent = scorer.spend(chosen.plan)
    assert spent == Decimal(12)
    assert wallet.balance == Decimal(8)
    assert [entry.good for entry in wallet.ledger] == ["motion", "compute"]


def test_pick_raises_when_nothing_is_affordable():
    scorer = TokenPlanCost(wallet=Wallet(balance=1))
    with pytest.raises(SpendDenied) as caught:
        scorer.pick((MotionPlan("only", path_length_m=1, duration_s=1),))
    assert caught.value.code == "unaffordable"


def test_pick_empty():
    scorer = TokenPlanCost(wallet=Wallet(balance=10))
    with pytest.raises(SpendDenied) as caught:
        scorer.pick(())
    assert caught.value.code == "no_actions"
