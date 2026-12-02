"""Reconcile the prepared master with every included source field and formula."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope = "module")
def inputs():
    master = pd.read_csv(ROOT/"modified_data/modelB_master.csv").set_index("year")
    dictionary = pd.read_csv(ROOT/"modified_data/modelB_data_dictionary.csv")
    raw = {path.name: pd.read_csv(path) for path in (ROOT/"raw_data").glob("*.csv") if path.name != "IMF_WEO.csv"}
    columns = ["COUNTRY", "INDICATOR", "TIME_PERIOD", "OBS_VALUE"]
    weo = pd.read_csv(ROOT/"raw_data/IMF_WEO.csv", usecols = columns)
    assert not weo.duplicated(["COUNTRY", "INDICATOR", "TIME_PERIOD"]).any()
    weo = weo.loc[weo["COUNTRY"].eq("Egypt, Arab Republic of")].pivot(index = "TIME_PERIOD", columns = "INDICATOR", values = "OBS_VALUE").sort_index()
    return master, dictionary, raw, weo


def test_raw_observation_keys_and_fiscal_dates(inputs):
    master, dictionary, raw, weo = inputs
    multirow = {"fiscal_risk_events.csv": "event", "mof_borrowing_plan.csv": "metric", "mof_external_redemptions.csv": "instrument", "mof_tbill_redemptions.csv": "maturity_month"}
    for name, frame in raw.items():
        keys = ["year", multirow[name]] if name in multirow else ["year"]
        assert not frame[keys].isna().any().any(), name
        assert not frame.duplicated(keys).any(), name
        assert not frame.duplicated().any(), name
        if "period_end" in frame:
            expected = pd.to_datetime(frame["year"].astype(str) + "-06-30")
            pd.testing.assert_series_equal(pd.to_datetime(frame["period_end"]), expected, check_names = False)
    bills = raw["mof_tbill_redemptions.csv"]
    fiscal_period = pd.to_datetime(bills["maturity_month"]).dt.to_period("Y-JUN")
    np.testing.assert_array_equal(fiscal_period.dt.qyear, bills["year"])
    assert dictionary["column"].is_unique
    assert set(dictionary["column"]) == set(master.reset_index().columns)


def test_all_73_master_columns_reconcile(inputs):
    master, dictionary, raw, weo = inputs
    expected = {}
    for row in dictionary.itertuples(index = False):
        field = row.original_column_or_formula
        if row.source_file == "IMF_WEO.csv" and field in weo:
            expected[row.column] = weo[field]
        elif row.source_file in raw:
            frame = raw[row.source_file]
            if not frame["year"].duplicated().any() and field in frame:
                expected[row.column] = frame.set_index("year")[field]
    nominal = weo["Gross domestic product (GDP), Current prices, Fiscal year, Domestic currency"]
    debt = weo["Gross debt, General government, Domestic currency"]
    net_interest = weo["Primary net lending (+) / net borrowing (-), General government, Percent of GDP"] - weo["Net lending (+) / net borrowing (-), General government, Percent of GDP"]
    exchange = nominal/weo["Gross domestic product (GDP), Current prices, US dollar"]
    expected.update({
        "weo_nominal_gdp_growth_pct": nominal.pct_change(fill_method = None)*100,
        "weo_gdp_deflator_growth_pct": weo["Gross domestic product (GDP), Price deflator, Index"].pct_change(fill_method = None)*100,
        "weo_net_interest_gdp_pct": net_interest,
        "weo_net_interest_egp_bn": net_interest/100*nominal,
        "weo_effective_interest_rate_pct": net_interest*nominal/debt.shift(1),
        "weo_implied_egp_per_usd": exchange,
        "weo_implied_fx_depreciation_pct": exchange.pct_change(fill_method = None)*100
    })
    dsa = raw["imf_dsa_decomposition.csv"].set_index("year").sort_index()
    gfn = raw["imf_gfn_baseline.csv"].set_index("year").sort_index()
    interest = dsa["effective_interest_rate_pct"]/100*dsa["public_debt_gdp_pct"].shift(1)/(1 + dsa["nominal_gdp_growth_pct"]/100)
    expected.update({
        "dsa_implied_other_financing_gdp_pct": gfn["gfn_gdp_pct"] - gfn["debt_service_gdp_pct"] + gfn["dsa_primary_surplus_gdp_pct"],
        "dsa_interest_proxy_gdp_pct": interest,
        "dsa_principal_proxy_gdp_pct": gfn["debt_service_gdp_pct"] - interest,
        "mof_existing_tbill_principal_egp_bn": raw["mof_tbill_redemptions.csv"].groupby("year")["principal_redemption_egp_bn"].sum(min_count = 1)
    })
    for instrument in ["concessional_loans", "eurobonds"]:
        frame = raw["mof_external_redemptions.csv"]
        expected[f"mof_plan_{instrument}_principal_usd_equiv_bn"] = frame.loc[frame["instrument"].eq(instrument)].set_index("year")["principal_redemption_usd_equiv_bn"]
    for metric in ["tbill_share", "tbond_share", "tbill_3m", "tbill_6m", "tbill_9m", "tbill_12m", "tbond_under_3y"]:
        frame = raw["mof_borrowing_plan.csv"]
        for bound in ["lower", "upper"]:
            expected[f"mof_plan_{metric}_{bound}_pct"] = frame.loc[frame["metric"].eq(metric)].set_index("year")[f"{bound}_pct"]
    expected.update({
        "TIME_PERIOD": pd.Series(master.index, index = master.index),
        "fiscal_year": pd.Series([f"FY{year - 1}/{str(year)[-2:]}" for year in master.index], index = master.index),
        "analysis_window": pd.Series(["historical" if year <= 2025 else "initial" if year == 2026 else "forecast" for year in master.index], index = master.index)
    })
    assert list(master.index) == list(range(2016, 2032))
    assert set(expected) == set(master.columns)
    for column, values in expected.items():
        pd.testing.assert_series_equal(master[column], values.reindex(master.index), check_names = False, check_dtype = False, check_exact = False, rtol = 1e-9, atol = 1e-9, obj = column)


def test_net_and_gross_interest_remain_distinct(inputs):
    master, dictionary, raw, weo = inputs
    fiscal = raw["imf_general_government_fiscal.csv"].set_index("year")
    # Source components are rounded to EGP billions; their sum can differ by 1 bn.
    np.testing.assert_allclose(fiscal["gross_interest_egp_bn"], fiscal["domestic_interest_egp_bn"] + fiscal["external_interest_egp_bn"], rtol = 0, atol = 1)
    assert (fiscal["interest_income_egp_bn"] > 0).all()
    assert not master.loc[2026:2031, "weo_net_interest_egp_bn"].equals(master.loc[2026:2031, "cr_gg_gross_interest_egp_bn"])
    # Macro-fiscal interest, WEO net interest and DSA interest proxy remain separate fields.
    assert len({"weo_net_interest_egp_bn", "cr_gg_gross_interest_egp_bn", "cr_gg_interest_income_egp_bn", "dsa_interest_proxy_gdp_pct"}.intersection(master.columns)) == 4
