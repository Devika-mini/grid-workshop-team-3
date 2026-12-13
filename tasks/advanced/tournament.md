# Tournament · Advanced — Compare teams on the same battery

The worst-case score is the lowest scenario score in a run. Ranking by it first makes a poor outcome visible even when the team has a high mean.

**Task.** Use this brief only if the 5 December decision keeps the tournament. Run the team's finished ensemble through `grid_ensemble.eval.run.run` on the full frozen battery with a fresh prediction and the same limits as every other team. Share one result per team; do not tune after seeing the full-battery scores.

**Check:** `make rung tournament RESULTS="a/result.json b/result.json"`, substituting the participating teams' result paths. It requires the same full battery and ranks by worst score first, then mean; if the check fails, it is not done.

**Trace.** Open the scenario with your lowest score and find a decision your team can defend or would change. Cite its step ID when you explain your result.
