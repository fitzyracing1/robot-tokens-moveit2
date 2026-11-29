# robot-tokens-moveit2

A [robot-tokens](https://github.com/fitzyracing1/robot-tokens) adapter that
weighs [MoveIt 2](https://github.com/moveit/moveit2) motion plans by token
cost. Path length is priced as `motion`, duration as `compute`, and joules
as `energy`. The cheapest affordable plan wins.

This is an unofficial adapter. It is not part of MoveIt or ROS 2, and
nothing here is submitted to those projects. Plans are ordinary Python
dataclasses, so CI does not need MoveIt or ROS.

## Install

```bash
pip install git+https://github.com/fitzyracing1/robot-tokens-moveit2.git@feat/initial
```

Until the implementation PR is merged, install from the `feat/initial` branch
as shown. Depends on [robot-tokens](https://github.com/fitzyracing1/robot-tokens).

## Usage

```python
from robot_tokens import Wallet
from robot_tokens_moveit2 import MotionPlan, TokenPlanCost

wallet = Wallet(balance=50, cap=40)
scorer = TokenPlanCost(wallet=wallet)
plans = (
    MotionPlan("short", path_length_m=1, duration_s=1),
    MotionPlan("long", path_length_m=5, duration_s=2, energy_j=3600),
)
chosen = scorer.pick(plans)
scorer.spend(chosen.plan)
```

## License

MIT. Copyright (c) 2026 Joshua Almeida
