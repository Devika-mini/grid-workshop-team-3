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
.PHONY: setup
setup:
	@printf "COLLECTOR_URL=%s\nCOLLECTOR_TOKEN=%s\nCOLLECTOR_TEAM=%s\n" "$(COLLECTOR_URL)" "$(COLLECTOR_TOKEN)" "$(COLLECTOR_TEAM)" > .env
	@echo "wrote .env (gitignored). Results post automatically; make rung ... --no-post opts out."

.PHONY: doctor predict
doctor:
	uv run python -m grid_ensemble.doctor $(ARGS)
predict:
	uv run python -m grid_ensemble.eval.predict_cli --rung "$(R)" --mean "$(MEAN)" --worst "$(WORST)" $(if $(TEAM),--team $(TEAM),) $(if $(NOTE),--note "$(NOTE)",)
