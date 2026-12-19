"""Tests for the bonus coverage gate, including independent layer thresholds."""

import importlib.util
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "check_bonus_coverage.py"
SPEC = importlib.util.spec_from_file_location("check_bonus_coverage", SCRIPT)
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)


@pytest.fixture
def coverage_report(tmp_path):
    report = {"files": {}}
    for layer in gate.LAYERS:
        source = tmp_path / "src" / "app" / layer / "module.py"
        source.parent.mkdir(parents=True)
        source.write_text("x = 1\n", encoding="utf-8")
        report["files"][source.relative_to(tmp_path).as_posix()] = {
            "summary": {"num_statements": 100, "covered_lines": 80}
        }
    return report


def test_exact_threshold_passes_both_layers(tmp_path, coverage_report):
    results = gate.evaluate_layers(coverage_report, tmp_path)
    assert all(result["passed"] for result in results.values())


@pytest.mark.parametrize("layer", gate.LAYERS)
def test_other_layer_cannot_hide_low_coverage(tmp_path, coverage_report, layer):
    for filename, entry in coverage_report["files"].items():
        entry["summary"]["covered_lines"] = 79 if f"/{layer}/" in filename else 100
    result = gate.evaluate_layers(coverage_report, tmp_path)
    assert not result[layer]["passed"]
    assert result[next(name for name in gate.LAYERS if name != layer)]["passed"]


def test_rounding_cannot_hide_low_coverage(tmp_path, coverage_report):
    coverage_report["files"]["src/app/controllers/module.py"]["summary"] = {
        "num_statements": 100000, "covered_lines": 79999
    }
    result = gate.evaluate_layers(coverage_report, tmp_path)
    assert f"{result['controllers']['percent']:.2f}" == "80.00"
    assert not result["controllers"]["passed"]


def test_unmeasured_source_fails_gate(tmp_path, coverage_report):
    missing = tmp_path / "src/app/controllers/unmeasured.py"
    missing.write_text("x = 1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Incomplete controllers coverage inventory"):
        gate.evaluate_layers(coverage_report, tmp_path)


def test_empty_coverage_report_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="Incomplete"):
        gate.evaluate_layers({"files": {}}, tmp_path)
