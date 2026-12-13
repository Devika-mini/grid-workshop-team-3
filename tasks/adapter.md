# Adapter — Bring your own policy

A policy chooses an action from an observation. Wrap the team's policy in a `GridAgent` so the controller can record its proposal without knowing how the policy works.

**Build.** Give the wrapper a stable, unique `agent_id`. Initialize the policy with any model weights or action-space settings it needs. Ask it for a Grid2Op action based on the observation, base action and reward. Use `@emitting` to send the action through `emit`; `propose` returns nothing, including when the policy abstains. Do not construct `Proposal` directly or call `env.step` from the wrapper. Leave confidence unset if the policy has no comparable confidence score.

```python
from grid2op.Action import BaseAction
from grid2op.Observation import BaseObservation

from grid_ensemble.contract.agent import Emitter, GridAgent, emitting


class TeamAgent(GridAgent[BaseObservation, BaseAction]):
    agent_id: str = "team-policy"

    @emitting
    def propose(self, obs: BaseObservation, base_action: BaseAction, reward: float,
                emit: Emitter[BaseAction]) -> None:
        action = self.policy_action(obs, base_action, reward)  # Implement using the team's policy.
        emit(action, "unclassified")  # Replace the label if the policy knows its regime.
```

**Check:** `uv run pytest tests/contract -q`, then include the adapter in your rung run and find a `propose` event with its ID and action fingerprint; if the check fails, it is not done.
