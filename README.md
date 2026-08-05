# Early Prediction of Post-Route Physical Design Data (ML)

Reproduction and extension of *Early Prediction of Post-Route Physical Design
Data Using a Machine Learning Model* (QPAIN 2025).

**Idea:** learn the mapping **Genus synthesis numbers → Innovus post-route
numbers**, so you can predict floorplan size, post-route power, and instance
counts *before* running place-and-route.

- **Inputs (18):** synthesis-stage features from Cadence Genus (frequency, I/O
  delay, 4 path-group delays, 4 power values, area, instance/flop counts,
  utilization, metal layers).
- **Outputs (8):** post-route metrics from Cadence Innovus (floorplan H/W,
  4 power values, 2 instance counts).
- **Model:** scikit-learn `MLPRegressor` (small neural net), with tree-model
  baselines (Random Forest / XGBoost / LightGBM) for comparison.

## Repo contents

| File | Purpose |
|---|---|
| `postroute_prediction.ipynb` | The ML pipeline — load, scale, train, evaluate, cross-validate, predict. Start here. |
| `make_sample_data.py` | Generates synthetic `dataset.csv` so the notebook runs before real data exists. |
| `dataset.csv` | Current dataset (synthetic placeholder until real EDA data replaces it). |
| `SETUP.md` | Python environment setup. |
| `SKY130_DATA_GUIDE.md` | Which open RTL designs to use + how to run the Genus/Innovus sweep and extract each of the 26 columns. |
| `IMPLEMENTATION_PLAN.md` | Full plan + a physical-design → ML glossary. |
| `requirements.txt` | Python dependencies. |

## Quick start (on any computer)

```bash
git clone https://github.com/mmzarif/<repo>.git
cd <repo>
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 make_sample_data.py          # regenerates dataset.csv (synthetic)
jupyter notebook postroute_prediction.ipynb
```

## Status

- [x] ML pipeline working on synthetic data
- [ ] Real Genus/Innovus dataset (sky130) — in progress
- [ ] Expand to more open RTL designs for a larger dataset

> The IEEE paper PDF is intentionally **not** included in this public repo
> (copyright).
