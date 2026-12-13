.PHONY: preflight check
preflight:
	uv run python -m grid_ensemble.preflight

check:
	uv run pytest
	uv run python -m grid_ensemble.eval.check

.PHONY: rung bundle-learner dist R0 R1 R2 R3 R4 R5 RT MK TA tournament
rung:
	@:

R0 R1 R2 R3 R4 R5:
	uv run python -m grid_ensemble.rungs $@

RT MK TA:
	uv run python -m grid_ensemble.day_checks $@ "$(TRACE)" "$(AGENT_ID)"

tournament:
	uv run python -m grid_ensemble.day_checks $@ "" "$(RESULTS)"

bundle-learner:
	uv run --locked python -m grid_ensemble.bundle

dist: bundle-learner
	uv run --locked python -m grid_ensemble.distribution
