# Egypt Debt Sustainability Research

Jupyter notebooks and datasets for examining Egypt's public debt dynamics, fiscal buffers, and gross financing needs (GFN). The DSA baseline and stress scenarios cover FY2026–2031.

Research memo: [Egypt Debt Risk Research Memo (PDF)](report/Egypt_Debt_Risk_Reseach_Memo.pdf)

## Repository structure

- `report/`: research memo PDF.

- `jupyter/`: data preparation, debt sustainability analysis, baseline calibration, and stress testing.
- `raw_data/`: IMF WEO data and supporting fiscal, debt, exchange-rate, and maturity datasets. Supporting CSV files include source and scope fields where available.
- `modified_data/`: prepared inputs, including `modelB_master.csv` and `modelB_data_dictionary.csv`.

## Setup

Install Python 3 and Git LFS, then clone this repository with Git. From the repository root:

```bash
git lfs install
git lfs pull
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m jupyter lab
```

`raw_data/IMF_WEO.csv` is stored with Git LFS because of its size. A plain source ZIP may contain an LFS pointer instead of the CSV; `git lfs pull` retrieves the actual data in a Git clone.

## Notebook workflow

1. `jupyter/data_structuring.ipynb`: extracts and prepares the Egypt WEO series, writing `egypt_eo.csv` and `expected_fx_rate.csv`.
2. `jupyter/debt_sustainability_modelling.ipynb`: examines debt dynamics, stock-flow adjustments, foreign-exchange effects, and the fiscal buffer using those prepared series.
3. `jupyter/DSA_baseline_GFN_modelling.ipynb`: uses the included `modified_data/modelB_master.csv` to calibrate the DSA baseline and reconcile debt and GFN.
4. `jupyter/stress_testing.ipynb`: uses the same master dataset to compare baseline, growth, FX, fiscal, rollover, combined, and custom scenarios.

The final two notebooks can be run independently using the included master dataset. The notebooks resolve data paths from the repository root or the `jupyter/` directory. Each notebook should be run from top to bottom in its own kernel.

## Reading the results

Debt, financing needs, and primary balances are generally expressed as percentages of GDP. The DSA notebooks convert growth, interest, and exchange-rate percentage inputs to fractions for calculation. Some debt-service and foreign-currency quantities are proxies or chart approximations; consult the dataset fields and data dictionary when interpreting them.

Saved notebook outputs are included. The stress notebook checks that its baseline reproduces the calibrated debt and GFN series.

## Source definitions and audit

Year labels denote fiscal years ending in June. The WEO analysis uses the October 2026 export; the DSA analysis uses the August 2026 country report and includes official creditor deposits at the central bank. The DSA notebooks retain a mixed-source FX calibration, documented in each notebook. WEO primary-minus-overall balance measures **net** interest; DSA interest and principal are proxies. These series should not be treated as interchangeable gross cash-interest measures.

See [the full notebook audit](AUDIT_REPORT.md) for fixes, preserved assumptions, data-coverage limits and numerical validation. After installing the optional validation dependencies, run:

```bash
python -m pip install -r requirements-test.txt
python -m pytest -q
```

The tests run all four notebooks in fresh kernels from both supported working directories, reconcile all 73 master-data columns to the included sources, and check numerical regression and malformed inputs. Tests use temporary copies of the input data. `modelB_master.csv` is a supplied research snapshot; the notebooks do not rebuild it from all supporting files.

## Phase 1 research completion

The solvency equations and stress transmission were reviewed against the existing simplified assumptions and retained. The baseline notebook now summarises MoF maturity concentration separately from IMF coverage and explains the FY2028 GFN increase. The stress notebook documents persistent FX effects, refinancing-cost transmission and historical scale comparisons for the unchanged shocks. Baseline FY2031 debt/GFN remain 71.6%/27.2%; Combined remains 83.0851%/29.5413%.

Run only the Phase 1 targeted checks with `python -m pytest tests/test_notebooks.py -k phase1 -q`. The full audit suite is separate and was not repeated for Phase 1.
