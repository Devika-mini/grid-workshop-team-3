"""The asset adapter may remove only the known unused alert coordinates."""

from types import SimpleNamespace

import numpy as np
import pytest

from orchestrators import ljn_battery


@pytest.mark.parametrize("nonzero_alert", [False, True])
def test_adapt_ljn_vectors_preserves_topology_and_refuses_active_alerts(tmp_path, monkeypatch, nonzero_alert):
    source = tmp_path / "source"
    (source / "assets").mkdir(parents=True)
    target = tmp_path / "adapted"
    target.mkdir()
    vectors = np.zeros((2, 1605))
    vectors[0, 100] = 1
    vectors[0, -1] = int(nonzero_alert)
    np.savez(source / "assets/actions.npz", action_space=vectors, counts=[10, 5])
    monkeypatch.setattr(ljn_battery, "LJN_PATH", source)

    class ActionSpace:
        def size(self):
            return 1583

        def __call__(self):
            return SimpleNamespace(attr_list_vect=["_raise_alert"], _raise_alert=np.zeros(0))

    env = SimpleNamespace(action_space=ActionSpace())
    if nonzero_alert:
        with pytest.raises(ValueError, match="cannot adapt"):
            ljn_battery.BatteryLJNAgent._compatible_asset(env, "actions.npz", target)
        assert not list(target.iterdir())
    else:
        path = ljn_battery.BatteryLJNAgent._compatible_asset(env, "actions.npz", target)
        with np.load(path) as adapted:
            np.testing.assert_array_equal(adapted["action_space"], vectors[:, :1583])
            np.testing.assert_array_equal(adapted["counts"], [10, 5])
