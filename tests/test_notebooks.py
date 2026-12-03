"""Fresh-kernel, data-integrity and regression checks; all writes use temporary copies."""
import json
import pickle
import shutil
import sys
from pathlib import Path

import nbformat
import numpy as np
import pandas as pd
import pytest
from jupyter_client import KernelManager
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
NAMES = ["data_structuring", "debt_sustainability_modelling", "DSA_baseline_GFN_modelling", "stress_testing"]
REFERENCE = json.loads((Path(__file__).with_name("reference_results.json")).read_text())


def sources(name):
    notebook = nbformat.read(ROOT/"jupyter"/f"{name}.ipynb", as_version = 4)
    return [cell.source for cell in notebook.cells if cell.cell_type == "code"]


@pytest.fixture(scope = "module")
def sandbox(tmp_path_factory):
    target = tmp_path_factory.mktemp("notebooks")
    for directory in ["jupyter", "raw_data", "modified_data"]:
        shutil.copytree(ROOT/directory, target/directory)
    return target


@pytest.fixture(scope = "module", params = ["root", "jupyter"])
def executed(request, sandbox):
    """Execute unchanged notebook code in a new Python kernel for every file."""
    results = {}
    keys = ["egypt_eo", "var_unit_table", "debt_to_gdp_df", "fiscal_buffer", "baseline_calibration_df", "baseline_df", "scenario_results", "custom_scenario_df"]
    for name in NAMES:
        notebook = nbformat.read(sandbox/"jupyter"/f"{name}.ipynb", as_version = 4)
        capture = sandbox/f"{name}-{request.param}.pkl"
        notebook.cells.append(nbformat.v4.new_code_cell(
            f"import pickle\nwith open({str(capture)!r}, 'wb') as audit_file:\n"
            f"    pickle.dump({{key: globals()[key] for key in {keys!r} if key in globals()}}, audit_file)"
        ))
        manager = KernelManager(kernel_name = "python3")
        manager.kernel_spec.argv[0] = sys.executable
        working_dir = sandbox if request.param == "root" else sandbox/"jupyter"
        try:
            NotebookClient(notebook, km = manager, timeout = 180, resources = {"metadata": {"path": str(working_dir)}}).execute()
        finally:
            if manager.has_kernel:
                manager.shutdown_kernel(now = True)
        for cell in notebook.cells:
            if cell.cell_type == "code":
                assert cell.execution_count is not None
                assert not any(output.output_type == "error" for output in cell.outputs)
                stderr = "".join(output.get("text", "") for output in cell.outputs if output.output_type == "stream" and output.name == "stderr")
                assert "Warning" not in stderr, stderr
        with capture.open("rb") as audit_file:
            results[name] = pickle.load(audit_file)
    return results


@pytest.mark.parametrize("name", NAMES)
def test_fresh_kernel_and_numeric_regression(executed, name):
    actual = executed[name].copy()
    if "scenario_results" in actual:
        actual.update({f"scenario_{key}": value for key, value in actual["scenario_results"].items()})
    for frame, columns in REFERENCE[name].items():
        for column, expected in columns.items():
            np.testing.assert_allclose(actual[frame][column], np.array(expected, dtype = float), rtol = 0, atol = 1e-9, equal_nan = True)


def test_metadata_and_interest_names(executed):
    results = executed["data_structuring"]
    units = results["var_unit_table"]
    assert len(units) == 10 and units["INDICATOR"].is_unique
    assert {"primary_balance", "overall_balance"}.issubset(set(units["INDICATOR"]))
    data = results["egypt_eo"]
    np.testing.assert_allclose(data["net_interest_expenditure_gdp"], data["primary_balance"] - data["overall_balance"])
    for old, new in [("interest_expenditure", "net_interest_expenditure"), ("effective_interest_rate", "net_effective_interest_rate")]:
        np.testing.assert_allclose(data[old], data[new], equal_nan = True)
    assert data.loc[2026, ["nominal_gdp_growth", "effective_interest_rate"]].isna().all()
    assert data.loc[2027:].notna().all().all()


def test_fiscal_timing_units_and_calibration(executed):
    data = executed["debt_sustainability_modelling"]["debt_to_gdp_df"]
    assert data["TIME_PERIOD"].dt.freq == pd.offsets.YearEnd(month = 6)
    assert data["TIME_PERIOD"].dt.end_time.dt.month.eq(6).all()
    baseline = executed["DSA_baseline_GFN_modelling"]["baseline_df"]
    assert baseline.loc[2027, "nominal_gdp_growth"] == pytest.approx(0.185)
    assert baseline.loc[2027, "effective_interest_rate"] == pytest.approx(0.161)
    raw = pd.read_csv(ROOT/"modified_data/modelB_master.csv").set_index("year")
    assert baseline.loc[2027, "fx_debt_share"] == raw.loc[2027, "imf_chart_fx_debt_share_approx"]
    assert baseline.loc[2027, "primary_balance"] == 3.6
    np.testing.assert_allclose(baseline["baseline_calib"], baseline["debt_gdp"], rtol = 0, atol = 1e-9)
    np.testing.assert_allclose(baseline.loc[2027:, "gfn_calib"], baseline.loc[2027:, "gfn_gdp"], rtol = 0, atol = 1e-9)


def execute_cells(name, count, monkeypatch, sandbox, transform = None):
    """Exercise notebook input guards without running figures or altering source files."""
    monkeypatch.chdir(sandbox)
    read_csv = pd.read_csv
    if transform is not None:
        def changed(path, *args, **kwargs):
            return transform(Path(path).name, read_csv(path, *args, **kwargs))
        monkeypatch.setattr(pd, "read_csv", changed)
    namespace = {}
    for code in sources(name)[:count]:
        exec(compile(code, name, "exec"), namespace)
    return namespace


@pytest.mark.parametrize("name,count", [(NAMES[1], 11), (NAMES[2], 5), (NAMES[3], 7)])
def test_shuffled_inputs_are_chronological(name, count, monkeypatch, sandbox):
    expected = execute_cells(name, count, monkeypatch, sandbox)
    actual = execute_cells(name, count, monkeypatch, sandbox, lambda name, data: data.sample(frac = 1, random_state = 12))
    key = "debt_to_gdp_df" if name == NAMES[1] else "baseline_df"
    pd.testing.assert_frame_equal(actual[key], expected[key])
    if name == NAMES[1]:
        pd.testing.assert_frame_equal(actual["baseline_calibration_df"], expected["baseline_calibration_df"])


@pytest.mark.parametrize("file,problem", [
    ("egypt_eo.csv", "duplicate"), ("egypt_eo.csv", "missing"),
    ("expected_fx_rate.csv", "duplicate"), ("expected_fx_rate.csv", "missing"),
    ("fx_debt_imf_chart.csv", "duplicate"), ("fx_debt_imf_chart.csv", "missing"),
    ("modelB_master.csv", "duplicate"), ("modelB_master.csv", "missing"),
    ("modelB_master.csv", "time_period"),
    ("modelB_master.csv", "nan"), ("modelB_master.csv", "zero_service"),
    ("modelB_master.csv", "share_percent"), ("modelB_master.csv", "growth_minus_100"),
    ("modelB_master.csv", "fx_minus_100")
])
def test_invalid_model_inputs_fail(file, problem, monkeypatch, sandbox):
    def transform(name, data):
        if name != file:
            return data
        key = "year" if "year" in data else "TIME_PERIOD"
        selected = data[key].eq(2027)
        if problem == "duplicate":
            return pd.concat([data, data.loc[selected]], ignore_index = True)
        if problem == "missing":
            return data.loc[~selected].copy()
        column, value = {
            "fiscal_label": ("fiscal_year", "FY2027/28"), "time_period": ("TIME_PERIOD", 2026),
            "nan": ("dsa_effective_interest_rate_pct", np.nan), "zero_service": ("dsa_debt_service_gdp_pct", 0),
            "share_percent": ("imf_chart_fx_debt_share_approx", 25.0),
            "growth_minus_100": ("dsa_nominal_gdp_growth_pct", -100), "fx_minus_100": ("weo_implied_fx_depreciation_pct", -100)
        }[problem]
        data.loc[selected, column] = value
        return data
    name, count = (NAMES[2], 5) if file == "modelB_master.csv" else (NAMES[1], 11)
    with pytest.raises(ValueError):
        execute_cells(name, count, monkeypatch, sandbox, transform)


@pytest.mark.parametrize("problem", ["duplicate", "missing_value", "unit", "scale", "fiscal_year"])
def test_invalid_weo_inputs_fail(problem, monkeypatch, sandbox):
    def transform(name, data):
        if name != "IMF_WEO.csv":
            return data
        selected = data["COUNTRY"].eq("Egypt, Arab Republic of") & data["TIME_PERIOD"].eq(2027) & data["INDICATOR"].eq("Gross debt, General government, Domestic currency")
        if problem == "duplicate":
            return pd.concat([data, data.loc[selected]], ignore_index = True)
        column, value = {"missing_value": ("OBS_VALUE", np.nan), "unit": ("UNIT", "US dollar"), "scale": ("SCALE", "Millions"), "fiscal_year": ("START_END_MONTHS_OF_REPORTING_YEAR", "January/December"), "vintage": ("PUBLICATION_DATE", "2025-10-01")}[problem]
        data.loc[selected, column] = value
        return data
    with pytest.raises(ValueError):
        execute_cells(NAMES[0], 5, monkeypatch, sandbox, transform)


@pytest.fixture
def scenario(monkeypatch, sandbox):
    namespace = execute_cells(NAMES[3], 7, monkeypatch, sandbox)
    return namespace["run_scenario"], namespace["baseline_df"]


@pytest.mark.parametrize("shock", [{"growth": {2026: 0.02}}, {"fx": {2032: 0.15}}, {"fiscal": {"2027": 1.0}}, {"rollover": {2027: np.inf}}, {"growth": {2027: np.nan}}, {"fx": {2027: -1}}, {"growth": {2027: 2.0}}, {"fiscal": []}])
def test_invalid_scenario_shocks_fail(scenario, shock):
    run_scenario, baseline = scenario
    with pytest.raises((ValueError, TypeError, AttributeError)):
        run_scenario(baseline, **shock)


def test_scenario_order_and_one_year_fiscal_impulse(scenario):
    run_scenario, baseline = scenario
    expected = run_scenario(baseline)
    pd.testing.assert_frame_equal(run_scenario(baseline.sample(frac = 1, random_state = 5)), expected)
    fiscal = run_scenario(baseline, fiscal = {2027: 1})
    assert fiscal.loc[2027, "debt_gdp"] - expected.loc[2027, "debt_gdp"] == pytest.approx(1)
    assert fiscal.loc[2027, "gfn_gdp"] - expected.loc[2027, "gfn_gdp"] == pytest.approx(1)


# Phase 1 checks use only model preparation/function cells, not full notebook runs.
def test_phase1_all_scenarios_unchanged(scenario):
    run_scenario, baseline = scenario
    shocks = {
        "Baseline": {}, "Growth": {"growth": {2027: 0.02, 2028: 0.02}},
        "FX": {"fx": {2027: 0.15}}, "Fiscal": {"fiscal": {2027: 1.0, 2028: 1.0}},
        "Rollover": {"rollover": {2027: 0.03, 2028: 0.03}},
        "Combined": {"growth": {2027: 0.02, 2028: 0.02}, "fx": {2027: 0.15}, "fiscal": {2027: 1.0, 2028: 1.0}, "rollover": {2027: 0.03, 2028: 0.03}},
        "custom_scenario_df": {"growth": {2027: 0.03}, "fx": {2027: 0.20}, "fiscal": {2027: 1.5}, "rollover": {2027: 0.04}}
    }
    for name, values in shocks.items():
        result = run_scenario(baseline, **values)
        key = name if name == "custom_scenario_df" else "scenario_" + name
        for column, expected in REFERENCE["stress_testing"][key].items():
            np.testing.assert_allclose(result[column], np.array(expected, dtype = float), rtol = 0, atol = 1e-9, equal_nan = True)
    zero = run_scenario(baseline)
    np.testing.assert_allclose(zero[["debt_gdp", "gfn_gdp"]], baseline[["debt_gdp", "gfn_gdp"]], rtol = 0, atol = 1e-9)


def test_phase1_persistent_fx_without_reapplying_level(scenario):
    run_scenario, baseline = scenario
    zero = run_scenario(baseline)
    result = run_scenario(baseline, fx = {2027: 0.15})
    np.testing.assert_allclose(result.loc[2027:, "fx_level_vs_baseline"], 1.15)
    for year in range(2027, 2032):
        principal_extra = baseline.loc[year, "principal_gdp"]*baseline.loc[year, "fx_service_share"]*0.15
        assert result.loc[year, "principal_gdp"] - zero.loc[year, "principal_gdp"] == pytest.approx(principal_extra)
    for year in range(2028, 2032):
        inherited_interest = baseline.loc[year, "effective_interest_rate"]*(result.loc[year - 1, "debt_gdp"] - zero.loc[year - 1, "debt_gdp"])/(1 + baseline.loc[year, "nominal_gdp_growth"])
        assert inherited_interest > 0
        assert result.loc[year, "interest_gdp"] - zero.loc[year, "interest_gdp"] == pytest.approx(inherited_interest)
    current_interest = baseline.loc[2027, "interest_gdp"]*baseline.loc[2027, "fx_service_share"]*0.15
    valuation = baseline.loc[2027, "fx_debt_share_prev"]*(1 + baseline.loc[2027, "change_exchange_rate"])*0.15*baseline.loc[2026, "debt_gdp"]/(1 + baseline.loc[2027, "nominal_gdp_growth"])
    assert result.loc[2027, "debt_gdp"] - zero.loc[2027, "debt_gdp"] == pytest.approx(valuation + current_interest)


def test_phase1_rollover_interest_and_carry(scenario):
    run_scenario, baseline = scenario
    zero = run_scenario(baseline)
    result = run_scenario(baseline, rollover = {2027: 0.03})
    first = 0.5*baseline.loc[2027, "principal_gdp"]*(1 - baseline.loc[2027, "fx_service_share"])*0.03
    assert result.loc[2027, "extra_rollover_interest_gdp"] == pytest.approx(first)
    for column in ["debt_gdp", "gfn_gdp", "interest_gdp"]:
        assert result.loc[2027, column] - zero.loc[2027, column] == pytest.approx(first)
    assert result.loc[2028, "extra_rollover_interest_gdp"] == pytest.approx(first*baseline.loc[2027, "gdp_index"]/baseline.loc[2028, "gdp_index"])
    assert result.loc[2029:, "extra_rollover_interest_gdp"].eq(0).all()
    assert (result.loc[2029:, "interest_gdp"] > zero.loc[2029:, "interest_gdp"]).all()


def test_phase1_recursive_gdp_and_fiscal_transmission(scenario):
    run_scenario, baseline = scenario
    zero = run_scenario(baseline)
    result = run_scenario(baseline, growth = {2027: 0.02, 2028: 0.02})
    gdp = baseline.loc[2026, "gdp_index"]
    for year in range(2027, 2032):
        growth = baseline.loc[year, "nominal_gdp_growth"] - (0.02 if year <= 2028 else 0)
        gdp = gdp*(1 + growth)
        expected = baseline.loc[year, "principal_gdp"]*baseline.loc[year, "gdp_index"]/gdp
        assert result.loc[year, "principal_gdp"] == pytest.approx(expected)
        assert result.loc[year, "interest_gdp"] == pytest.approx(baseline.loc[year, "effective_interest_rate"]*result.loc[year - 1, "debt_gdp"]/(1 + growth))
    fiscal = run_scenario(baseline, fiscal = {2027: 1.0})
    for column in ["debt_gdp", "gfn_gdp"]:
        assert fiscal.loc[2027, column] - zero.loc[2027, column] == pytest.approx(1.0)


def test_optional_metadata_and_history_do_not_block_model(monkeypatch, sandbox):
    def transform(name, data):
        if name == "modelB_master.csv":
            data = data.loc[data["year"].ne(2016)].copy()
            data["fiscal_year"] = "display label"
        return data
    namespace = execute_cells(NAMES[2], 5, monkeypatch, sandbox, transform)
    assert list(namespace["baseline_df"].index) == list(range(2026, 2032))


def test_weo_publication_timestamp_is_metadata(monkeypatch, sandbox):
    def transform(name, data):
        if name == "IMF_WEO.csv":
            data["PUBLICATION_DATE"] = "2026-10-13"
        return data
    namespace = execute_cells(NAMES[0], 5, monkeypatch, sandbox, transform)
    assert list(namespace["egypt_eo"].index) == list(range(2026, 2032))
