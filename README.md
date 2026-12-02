# Egypt Debt Sustainability Research

Jupyter notebooks and datasets for examining Egypt's public debt dynamics, fiscal buffers, and gross financing needs (GFN). The DSA baseline and stress scenarios cover FY2026–2031.

## Repository structure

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
