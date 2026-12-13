"""Build and smoke-test the learner copy without packaging the smoke environment."""

import os
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Final
from xml.etree import ElementTree

BRIEFS: Final = (
    ("core/R0", "make rung R0", "R0"), ("core/R1", "make rung R1", "R1"),
    ("core/R2", "make rung R2", "R2"), ("core/RT", "make rung RT", "reading task"),
    ("stretch/R3", "make rung R3", "R3"), ("stretch/R4", "make rung R4", "R4"),
    ("stretch/MK", "make rung MK TRACE=trace.jsonl AGENT_ID=partner-id", "day-time only"),
    ("stretch/TA", "make rung TA TRACE=audit.jsonl", "instructor graded"),
    ("advanced/R5", "make rung R5", "R5"),
    ("advanced/tournament", 'make rung tournament RESULTS="a/result.json b/result.json"', "day-time only"),
    ("adapter", "uv run pytest tests/contract -q", "not run by bundle"),
)


class BundleError(RuntimeError):
    """The temporary copy failed the learner smoke test."""

# Never copied into the learner copy: instructor material, build output, caches,
# scratch files, and the devcontainer (the laptop path is `uv sync`, so learners do not need it).
EXCLUDED: Final = (
    "solutions", "build", ".venv", ".git", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache",
    ".env", ".env.*", "pytest-of-*", "uv-*.lock", ".tmp*", ".devcontainer",
)

# The learner copy keeps only the contract tests and the environment test; the
# infrastructure tests (llm, observability, eval, control, plan) stay behind.
LEARNER_TESTS: Final = frozenset({"contract", "test_env.py", "__init__.py"})


SOLUTIONS_REFERENCE: Final = re.compile(r"(?:^|\W)solutions(?:\.|/)")


def _references_solutions(path: Path) -> bool:
    """A test module that imports the instructor package cannot ship to learners."""
    return path.suffix == ".py" and bool(SOLUTIONS_REFERENCE.search(path.read_text(encoding="utf-8", errors="replace")))


def _without_instructor_files(directory: str, names: list[str]) -> set[str]:
    """Keep the learner tests, and exclude EXCLUDED plus solution-importing modules."""
    skipped = shutil.ignore_patterns(*EXCLUDED)(directory, names)
    location = Path(directory)
    if location.name == "tests" and "tests" in location.parts:
        skipped.update(name for name in names if name not in LEARNER_TESTS)
    if "tests" in location.parts:
        skipped.update(
            name
            for name in names
            if name not in skipped and _references_solutions(location / name)
        )
    return skipped


def _copy_package_licences(copy: Path, package_root: Path) -> None:
    """Ship the workshop licence and notices with the learner copy."""
    for name in ("LICENSE", "NOTICE"):
        source = package_root / name
        if source.is_file():
            _ = shutil.copyfile(source, copy / name)


def _results(report: Path) -> dict[str, str]:
    results: dict[str, str] = {}
    cases = ElementTree.parse(report).iter("testcase")
    for case in cases:
        name = case.attrib["name"]
        if not name.startswith("test_rung[") or not name.endswith("]"):
            raise BundleError(f"unexpected test: {name}")
        rung = name.removeprefix("test_rung[").removesuffix("]")
        expected = f"not implemented: {rung}"
        failure = case.find("failure")
        if rung in results:
            raise BundleError(f"duplicate test: {name}")
        if rung == "R0" and len(case) == 0:
            results[rung] = "pass"
        elif failure is not None and (failure.text or "").strip().splitlines()[-1:] == [
            f"E   grid_ensemble.rungs.NotImplementedRung: {expected}"
        ]:
            results[rung] = "not implemented"
        else:
            raise BundleError(f"unexpected result for {rung}: {ElementTree.tostring(case, encoding='unicode')}")
    expected_results = {f"R{i}": "pass" if i == 0 else "not implemented" for i in range(6)}
    if results != expected_results:
        raise BundleError(f"unexpected rung results: {results}")
    return results


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    build = root / "build"
    build.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="bundle-", dir=build) as work:
        scratch = Path(work)
        copy = scratch / "learner"
        report = scratch / "rungs.xml"
        _ = shutil.copytree(root, copy, ignore=_without_instructor_files, symlinks=True)
        _copy_package_licences(copy, root.parent)
        env = {**os.environ, "UV_PROJECT_ENVIRONMENT": str(scratch / "venv"),
               "PYTHONDONTWRITEBYTECODE": "1", "TMPDIR": str(scratch)}
        test = subprocess.run(
            ["uv", "run", "--locked", "pytest", "orchestrators", "-q", "--tb=line",
             "-p", "no:cacheprovider", f"--junitxml={report}"],
            cwd=copy, env=env, check=False,
        )
        if test.returncode != 1 or not report.is_file():
            raise BundleError(f"expected five not-implemented failures; pytest exited {test.returncode}")
        results = _results(report)
        lines = ["# Workshop orientation", "", "Start at [the task index](tasks/README.md).", "",
                 "| Brief | Check | Fresh copy |", "|---|---|---|"]
        for brief, command, key in BRIEFS:
            lines.append(f"| [{brief}](tasks/{brief}.md) | `{command}` | {results.get(key, key)} |")
        _ = (copy / "ORIENTATION.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        learner = build / "learner"
        if learner.exists():
            _ = learner.rename(scratch / "previous")
        _ = copy.rename(learner)
    print("Learner copy: build/learner (R0 passes; R1–R5 not implemented)")


if __name__ == "__main__":
    main()
