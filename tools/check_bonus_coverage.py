"""Require at least 80% statement coverage in each MVC data-access/HTTP layer."""

import argparse
import json
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LAYERS = ("controllers", "repositories")
THRESHOLD = 80


def evaluate_layers(report, root=ROOT):
    """Sum measured statements per layer; reject incomplete source inventories."""
    root = Path(root).resolve()
    files = {
        (root / filename.replace("\\", "/")).resolve(): info
        for filename, info in report["files"].items()
    }
    results = {}
    for layer in LAYERS:
        # Empty package markers have no executable statements.
        expected = {
            source.resolve()
            for source in (root / "src" / "app" / layer).rglob("*.py")
            if source.read_text(encoding="utf-8-sig").strip()
        }
        missing = expected.difference(files)
        if not expected or missing:
            paths = ", ".join(str(path.relative_to(root)) for path in sorted(missing))
            raise ValueError(f"Incomplete {layer} coverage inventory: {paths or 'no source files'}")
        covered = total = 0
        for source in expected:
            summary = files[source]["summary"]
            measured = summary["num_statements"]
            executed = summary["covered_lines"]
            if not isinstance(measured, int) or not isinstance(executed, int) or not 0 <= executed <= measured:
                raise ValueError(f"Invalid coverage counts: {source.relative_to(root)}")
            covered += executed
            total += measured
        if not total:
            raise ValueError(f"No executable statements measured for {layer}")
        # Compare the exact counts rather than a rounded displayed percentage.
        results[layer] = {
            "covered": covered,
            "total": total,
            "percent": covered * 100 / total,
            "passed": covered * 100 >= THRESHOLD * total,
        }
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, help="pytest-cov JSON report")
    args = parser.parse_args()
    try:
        results = evaluate_layers(json.loads(args.report.read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Coverage verification failed: {error}\n")

    lines = [
        "## Bonus Part 3 - Statement coverage",
        "",
        "| Layer | Covered statements | Total statements | Coverage | Target | Result |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for layer, result in results.items():
        status = "PASS" if result["passed"] else "FAIL"
        lines.append(
            f"| {layer} | {result['covered']} | {result['total']} | "
            f"{result['percent']:.2f}% | {THRESHOLD}% | {status} |"
        )
    summary = "\n".join(lines) + "\n"
    print(summary)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as output:
            output.write(summary)
    return 0 if all(result["passed"] for result in results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
