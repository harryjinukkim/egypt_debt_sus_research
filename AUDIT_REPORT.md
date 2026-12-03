# Notebook audit — 2 December 2026

Scope: all four notebooks, repository setup, and the raw/prepared CSV inputs they use. Reference revision: `9b6e394aebac48e364254c709abfee957ded277e`. The audit fixes code and documentation; it does not update source vintages, replace economic assumptions, or reinterpret residuals as identified transactions.

## Indicator selection and missing comma

**Fixed — `data_structuring.ipynb`.** The adjacent primary-balance and overall-balance strings were implicitly concatenated in `var_list`. This excluded both indicators from the metadata table, although the separate pivot/rename mapping still supplied their numerical values. One indicator mapping now drives selection, names and metadata, eliminating both the missing-comma defect and the duplicated mapping. The metadata table has ten unique indicators and includes both balances. Duplicate metadata rows across years are removed; duplicate observations are rejected, not averaged or dropped.

## DataFrame merges

**Fixed — `debt_sustainability_modelling.ipynb`.** The right joins did not change the current complete sample, but their intended anchor was unclear. Unchecked key duplication could multiply rows; the intermediate blanket `dropna()` could remove valid years; missing inputs could survive into lagged calculations. The six-year debt panel now anchors explicit left joins with `validate = "one_to_one"`. Required FX inputs must cover every model year. Missing/duplicate years raise errors. Recursive projections select the exact requested year instead of using the last available earlier year. Index-aligned decomposition assignments use copies of the same sorted panel. Fiscal-buffer calculations use their own DataFrame columns. The misspelled output label `chnage_debt_gdp` is corrected to `change_debt_gdp`.

## Sorting and annual lags

**Fixed/strengthened — all notebooks.** Fiscal-year keys are validated and sorted before `shift()`, `diff()`, `pct_change()`, cumulative GDP growth, recursive calculations and year-range slicing. `pct_change(fill_method = None)` explicitly prohibits implicit filling. The DSA baseline already sorted its six-year window; the full master panel and scenario-function inputs are now sorted too. Tests shuffle input rows and verify identical results.

## Duplicate observations, fiscal years and missing data

- No duplicate observation keys were found in the WEO export, the 16-row master panel, or the supporting CSVs when their actual observation keys were used. Repeated years in event, instrument, monthly-redemption and borrowing-plan files are valid multirow data; their composite keys are checked.
- WEO metadata maps FY(t−1/t) to year t. Fiscal/debt/GDP series report July–June; CPI/current-account month fields are empty but their methodology notes specify the same fiscal-year mapping. These metadata gaps are checked against the notes rather than filled without evidence.
- The notebooks previously represented these labels with calendar-year Periods. They now use `Y-JUN`, so FY2026 ends on 30 June 2026. This corrects period semantics without shifting any observation or changing a value. Master `year`, `TIME_PERIOD` and `fiscal_year`, source `period_end`, and monthly T-bill fiscal-year mappings are checked for consistency.
- Required model inputs are finite and complete for FY2026–2031. FY2026 lag-dependent quantities remain missing where that notebook starts at FY2026. The FY2025 lag available elsewhere is deliberately not imported into the initial condition.
- Missing historical/supporting data remain missing: yield history has three observations versus ten WEO observations; later T-bill maturity amounts are unavailable rather than zero. The partial maturity table is contextual and not used as the principal repayment schedule.
- All 73 master columns are reconciled to the included raw files or documented formulas, including multirow aggregation and rate conversions. This checks the prepared snapshot; the repository still lacks a general master-data build script for updating it to a new source vintage.

## Percentages, fractions and denominators

**Verified and guarded.** Debt, balances, debt service and GFN remain in percent of GDP. DSA growth, effective interest and WEO FX percentage rates are divided by 100 exactly once. FX debt/service shares are fractions and are not divided again. WEO GDP growth and the net effective interest proxy are already fractions. GDP and debt currency levels use the same EGP-billion scale; the EGP/USD conversion uses two GDP series in billions with matching fiscal timing.

Checks now reject non-finite inputs, non-positive GDP/FX/service denominators, growth or FX rates at/below −100%, invalid FX shares and negative principal proxies before they propagate. Custom shocks must be finite numeric values keyed by integer forecast years FY2027–2031; previously out-of-window or string year keys could be silently ignored. No new shock magnitude, sign restriction or economic calibration was introduced.

## Net versus gross interest expenditure

**Clarified without substituting a different series.** WEO primary balance minus overall balance is the net-interest measure used by this project. New `net_interest_expenditure_gdp`, `net_interest_expenditure` and `net_effective_interest_rate` columns make this explicit. The original three names remain compatibility aliases, so downstream code and numbers remain usable.

The country-report gross-interest and interest-income fields stay separate. Domestic/external interest is not a domestic/foreign-currency split. The DSA `interest_gdp = i_t*d_(t−1)/(1 + g_t)` remains an effective-rate proxy, and `principal_gdp` remains debt service less that proxy. Neither is relabelled as observed gross cash interest or an actual maturity ladder. Gross-interest components reconcile within the source's EGP-billion rounding.

## WEO and IMF DSA coverage and forecast vintages

| Input | Vintage and definition | Treatment |
|---|---|---|
| WEO export | October 2026; `PUBLICATION_DATE` 2026-10-13, country update 2026-09-24; general-government series | Separate WEO analysis; source vintage checked explicitly |
| IMF DSA baseline | August 2026 Country Report 26/224; staff report completed 17 July 2026; Figure 4 | Public-debt perimeter includes official creditor deposits at the CBE |
| DSA primary surplus | Figure 4 excludes interest revenue | Kept separate from the macro-fiscal/WEO balance definitions |
| FX debt share | Visual approximation of Figure 3, labelled general government | Approximation retained; no exact coverage bridge inferred |
| FX depreciation | October WEO domestic/USD GDP ratio | Annual conversion proxy, not an observed end-period rate |

The [IMF report, Annex II Figures 2–4](https://www.imf.org/-/media/files/publications/cr/2026/english/1egyea2026002.pdf#page=67) confirms the DSA perimeter and balance-definition caveat. The raw WEO export itself provides its vintage and fiscal conventions. The stale data-dictionary source filename `IMF_WEO(1).csv` is corrected to `IMF_WEO.csv`.

**Unresolved modelling limitations, deliberately retained:** the FX decomposition combines DSA chart shares with WEO FX assumptions; the series differ in vintage, timing and possibly perimeter. No numerical coverage adjustment is justified by the available inputs. The WEO recursive counterfactual assumes zero SFA. The DSA baseline uses residual calibration, so exact reproduction is an accounting check, not independent forecast validation. Other SFA and other GFN are different residuals and are not identified asset-sale proceeds, arrears or contingent liabilities.

## Stress-test assumptions and limitations

The original standard and custom scenarios are preserved. Growth shocks affect nominal growth, fiscal shocks are percentage points of GDP, FX shocks are multiplicative, and rollover shocks are interest-rate fractions. FX levels persist in the principal proxy; FX debt/service shares stay at baseline. The extra FX-interest adjustment is contemporaneous. Domestic rollover costs are allocated half to the current year and half to the next, with no further direct carry. Residual SFA and other GFN remain fixed. There is no endogenous fiscal response, contractual maturity-ladder repricing, or failed-rollover funding gap. Historical statistics are descriptive; they do not estimate the selected shock sizes.

These are modelling choices to revisit explicitly in future research, not silently correct during a code audit.

## Fresh-kernel execution and validation

Validation uses actual Jupyter kernels through `nbclient`, not just sequential `exec()` calls. Every notebook is executed from top to bottom in its own fresh kernel, once with the repository root as the working directory and once from `jupyter/`. The test suite uses temporary copies and does not overwrite the checkout's data or saved outputs.

The numerical reference in `tests/reference_results.json` was captured from the pre-audit code at the reference revision, omitting only its package-install commands. Comparisons use absolute tolerance `1e-9` and include the WEO paths, all DSA baseline numeric columns, every standard scenario and the custom scenario. The audit additionally verifies debt/GFN reconciliation and the fiscal-buffer identity.

Run validation after fetching the Git LFS data:

```bash
python -m pip install -r requirements-test.txt
python -m pytest -q
```

**Result: 49 tests passed, including eight complete fresh-kernel notebook runs (four notebooks × two working directories).** No numerical regression exceeded the stated tolerance. Input-defect tests confirm clear failures for duplicate/missing years, inconsistent fiscal labels, changed WEO vintage/units, non-finite values, invalid shares and malformed shocks.

Tested environment: Python 3.12.7, pandas 3.0.2, NumPy 2.4.4, nbclient 0.11.0, nbformat 5.11.1. Dependency versions are recorded as validation evidence, not a claim of compatibility with every Python/pandas release.

Numerical checkpoints (unchanged): baseline debt/GDP 91.1% in FY2026 and 71.6% in FY2031; baseline GFN 42.0% and 27.2%; Combined FY2031 debt/GDP approximately 83.0851%; Combined FY2028 GFN approximately 42.5911%.

## Package installation and redundant code

Removed notebook `%pip install pandas` commands; installation belongs in the documented environment setup. Removed repeated indicator mappings, repeated metadata rows, the intermediate FX merge/dropna chain, and redundant post-division checks now performed before division. Notebook cell IDs are valid and saved outputs are refreshed. The DSA preparation steps remain in both DSA notebooks so each can run independently without hidden kernel state or cross-notebook execution.

The raw CSV files and `modelB_master.csv` are unchanged. `egypt_eo.csv` gains the three explicit net-interest aliases after the original columns. `expected_fx_rate.csv` now writes integer year labels instead of floating-point labels (for example, 2026 instead of 2026.0). All existing numerical values remain unchanged. Directory locations, model equations, variable naming conventions and plot structure are preserved except for the documented typo and clarity additions.

## Validation simplification — 3 December 2026

Superseding the original guard inventory above: removed the exact WEO publication-timestamp gate, redundant empty-input and pivot-duplicate checks, the full historical-panel requirement, display-only fiscal-label checks, the optional net-rate alias comparison, and repeated baseline validation inside `run_scenario()`. The scenario function expects the baseline prepared and validated by its preceding cells. Shock-year membership, finite shock values, post-shock growth/FX limits, finite results and accounting checks remain. Detailed dictionary/type checks were removed; malformed inputs can now fail through native Python/NumPy errors. Numeric shock values follow Python numeric semantics.

Unit, fiscal-timing, required model-year, finite-input, denominator and share checks remain at input boundaries. Pivot and validated joins still reject duplicate keys. Descriptive fiscal labels remain covered by source-data tests. Source vintages remain documented; replacing a source vintage requires reviewing those notes rather than relying on an exact timestamp-string comparison. Equations and economic assumptions are unchanged.
