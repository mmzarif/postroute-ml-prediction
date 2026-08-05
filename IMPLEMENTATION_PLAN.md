# Implementation Plan — Early Prediction of Post-Route Data with ML

**Paper:** *Early Prediction of Post-Route Physical Design Data Using a Machine Learning Model* (QPAIN 2025)

**Your background:** Strong in physical design, Cadence Genus, Cadence Innovus. New to machine learning.

**Goal of the paper (in PD terms):** Build a model that, given the numbers you already see at the **synthesis stage in Genus**, predicts the numbers you would normally only see **after place-and-route in Innovus** — floorplan size, post-route power, and instance counts. This lets you catch problems before spending hours on PnR.

---

## Part 0 — A 10-minute ML crash course (in language you already know)

Think of the ML model as an **empirical characterization curve**, like a delay-vs-load lookup table in a `.lib` file — but fitted automatically from data instead of hand-measured.

| ML term | What it actually means for you |
|---|---|
| **Feature (input, X)** | A synthesis-stage number you feed in (e.g. Genus total power, reg2reg delay). Like the axes of a lookup table. |
| **Target / label (output, y)** | A post-route number you want predicted (e.g. floorplan height). |
| **Regression** | Predicting a *continuous number* (power, area), not a category. This is our task. |
| **Training** | Fitting the curve to known (synthesis → post-route) example pairs. |
| **Model** | The fitted curve/function. |
| **Train/test split** | Fit on 80% of your designs, then check accuracy on the 20% the model never saw — proves it generalizes, not memorizes. |
| **Scaling / normalization** | Rescaling all inputs to a comparable range so "power in mW" and "instance count in 100,000s" don't dominate each other. Like normalizing units. |
| **Neural network (MLP)** | A flexible function made of layers of weighted sums + a non-linear bend (ReLU). Fits curved relationships automatically. |
| **Random Forest / XGBoost / LightGBM** | Alternative models built from many decision trees (nested if/else splits). Often strong on small tabular data. |
| **R² (R-squared)** | Goodness of fit. 1.0 = perfect, 0 = no better than guessing the average. Paper got 0.85–0.98. |
| **RMSE** | Root-mean-square error — average size of the miss, in the output's own units (mW, µm, count). Lower is better. |
| **Feature importance** | Which inputs actually drove the prediction. Sanity check that the model learned real physics, not noise. |
| **Epoch / iteration** | One pass of the fitting algorithm nudging the weights. `max_iter=500` = up to 500 passes. |
| **Overfitting** | Model memorizes the 147 examples but fails on new designs. The real risk here — the dataset is tiny. |

**The single most important thing to understand:** this project is 70% *data generation* (your Genus/Innovus work) and 30% *ML* (a few dozen lines of Python). The paper's model itself is small and standard. The value and the difficulty are in producing a clean dataset.

---

## Part 1 — What the paper actually built (the spec we're reproducing)

**Dataset:** 7 RTL designs × 21 configurations = **147 rows**. Each row is one full run: synthesis in Genus + PnR in Innovus.

**18 input features (all extracted from Genus synthesis):**
1. PDK / technology node
2. Operating frequency (MHz)
3. I/O delay (as % of clock period)
4. reg2reg timing arc delay (ps)
5. reg2out timing arc delay (ps)
6. in2reg timing arc delay (ps)
7. in2out timing arc delay (ps)
8. Leakage power (mW)
9. Internal power (mW)
10. Switching power (mW)
11. Total power (mW)
12. Design area estimate (µm²)
13. Instance count
14. Sequential (flop) instance count
15. Floorplan utilization (%)
16. Top metal layer
17. Bottom metal layer
18. Total routing layers used

**8 target outputs (all extracted from Innovus post-route):**
1. Floorplan height (µm)
2. Floorplan width (µm)
3. Post-route leakage power (mW)
4. Post-route internal power (mW)
5. Post-route switching power (mW)
6. Post-route total power (mW)
7. Post-route instance count
8. Route instance count

**Final model chosen:** scikit-learn `MLPRegressor` (a small neural net), 2 hidden layers of 100 and 50 neurons, ReLU, Adam solver, `StandardScaler` on inputs and outputs, 80/20 split. They also compared Random Forest, XGBoost, LightGBM, and a multitask NN — but picked the single MLP for its stability/reproducibility.

**Results to aim for:** R² between 0.85 and 0.98 per output; most predictions within ±10% on floorplan size and power.

---

## Part 2 — Environment setup

Assumption: you'll do the ML on a normal Linux/WSL machine in Python (the paper used a Kaggle notebook, which is just free hosted Python — optional).

**Steps:**
1. Install Python 3 and a virtual environment.
2. Install the libraries: `numpy`, `pandas` (tables/CSV), `scikit-learn` (the model + scaling + metrics), `matplotlib` + `seaborn` (plots), and optionally `xgboost`, `lightgbm` for the model comparison.
3. Use a Jupyter notebook (or VS Code) so you can run step-by-step and see plots — closest experience to an interactive tool.

No GPU needed. This model trains in seconds on a laptop.

---

## Part 3 — Data generation (YOUR domain — the real work)

This is where your PD expertise carries the project. You need to run Genus → Innovus many times and **automatically extract the 26 numbers per run** into a table. The paper used only 7 designs — we are **not** limited to that. Aim for **15–20+ distinct designs** spanning tiny → large (see `SKY130_DATA_GUIDE.md`); more designs is the biggest lever for a model that generalizes.

### 3.1 Pick RTL designs and create configurations
- Choose several open RTL designs (e.g. from OpenCores, or your own): a small ALU, a FIFO, an AES core, a RISC-V core, etc. Variety of size matters.
- For each design, create ~multiple **configurations** by sweeping knobs (this is how the paper got 21 specs per design). Adding designs generalizes better than adding configs of the same design, but configs are cheap extra rows. Sweep things like:
  - Target clock frequency (e.g. 100 / 200 / 500 / 800 MHz)
  - Target floorplan utilization (e.g. 60% / 70% / 80%)
  - I/O delay percentage
  - PDK/library corner if you have more than one
- **Why:** each configuration becomes one training row. More varied rows = a model that generalizes.

### 3.2 Automate the flow with a script wrapper
Write one master script (shell/Make/Python) that loops over `(design, config)` and for each:
1. Runs Genus synthesis with the config's SDC (clock, I/O delays) and floorplan/util settings.
2. Dumps Genus reports.
3. Runs Innovus PnR through route.
4. Dumps Innovus reports.
5. Parses both sets of reports and appends **one row** to a master CSV.

### 3.3 Extracting the 18 Genus inputs (TCL — starting points, adapt to your setup)
- **Frequency / I/O delay:** you set these in the SDC (`create_clock`, `set_input_delay`, `set_output_delay`) — so record the values you configured directly.
- **PDK / metal layers / total routing layers:** known from your library/LEF and constraints — record from config.
- **Power (leakage / internal / switching / total):** `report_power` in Genus.
- **Area:** `report_area` (design area) / `report_gates`.
- **Instance count & sequential count:** `report_area` / `report_gates` shows total cells and sequential (flop) cells.
- **Timing arc delays** (reg2reg, reg2out, in2reg, in2out): these are the four classic **path groups**. Define path groups and report the worst/representative path delay for each:
  - reg2reg: register-to-register paths
  - reg2out: register-to-output
  - in2reg: input-to-register
  - in2out: input-to-output (feedthrough)
  - Use `report_timing` per path group, or `group_path`/`report_timing -from -to`, and record the arrival/path delay in ps.
- **Floorplan utilization:** the target utilization you set for the run.

### 3.4 Extracting the 8 Innovus outputs (TCL — starting points)
- **Floorplan height / width:** query the die/core bounding box, e.g. via `dbGet top.fPlan.box` (returns coordinates → compute width and height in µm).
- **Post-route power (all four):** `report_power` after routing.
- **Post-route instance count:** total instances after PnR (includes added buffers/CTS cells) — e.g. `dbGet -p top.insts` count, or the design summary.
- **Route instance count:** the routed-net/route-related count as the paper defines it — confirm which metric matches (likely number of routed nets/segments or instances touched by routing); document your exact definition so it's consistent across all rows.

> **Important:** the exact TCL commands vary by tool version and your PDK. Treat the above as the checklist of *what* to extract; nail down the precise commands once against a single design, verify the numbers by hand, then lock them into the automation.

### 3.5 The master CSV
Produce one file `dataset.csv` with **26 columns** (18 inputs + 8 outputs) and one row per run. This CSV is the entire interface between your PD work and the ML work. Example header:

```
pdk,freq_mhz,io_delay_pct,reg2reg_ps,reg2out_ps,in2reg_ps,in2out_ps,
leak_pow_mw,int_pow_mw,sw_pow_mw,tot_pow_mw,area_um2,inst_count,seq_inst_count,
fp_util_pct,top_metal,bot_metal,total_layers,
pr_fp_height_um,pr_fp_width_um,pr_leak_mw,pr_int_mw,pr_sw_mw,pr_tot_mw,
pr_inst_count,route_inst_count
```

**Milestone 1:** a clean `dataset.csv` with as many rows as you can generate. The paper's 147 is a floor, not a target — more designs/configs is better. Even 30–50 rows lets you build the whole pipeline first, then scale up. (The included `make_sample_data.py` already produces a 900-row synthetic set across 20 designs so you can develop against realistic volume before real data exists.)

---

## Part 4 — The ML pipeline (the Python part, ~1 notebook)

Each step below is short. I'll implement them as notebook cells.

### 4.1 Load & inspect
- Read `dataset.csv` with pandas.
- Split columns into `X` (18 inputs) and `y` (8 outputs).
- Handle the one categorical input, PDK, by encoding it as a number (one-hot / label encoding).
- Quick sanity plots: distributions, and a correlation check (do high-power synthesis rows map to high post-route power? They should).

### 4.2 Train/test split
- `train_test_split(..., test_size=0.20, random_state=42)` — exactly the paper's 80/20.

### 4.3 Scale
- `StandardScaler` fit on the **training X**, applied to train and test (fit only on train to avoid leaking test info). Same for `y`.

### 4.4 Build & train the model
- `MLPRegressor(hidden_layer_sizes=(100,50), activation='relu', solver='adam', max_iter=500, random_state=42, n_iter_no_change=10)`.
- `.fit(X_train_scaled, y_train_scaled)` — one call trains it and predicts all 8 outputs at once.

### 4.5 Evaluate
- Predict on the test set, invert the scaling to get real units.
- Compute **R²** and **RMSE per output** (loop over the 8 columns).
- Make actual-vs-predicted scatter plots (points near the diagonal = good) and the bar charts the paper shows.
- Target: R² 0.85–0.98. If far below, see Part 6.

### 4.6 Feature importance
- Use **permutation importance** (`sklearn.inspection.permutation_importance`) — more trustworthy than the paper's raw-weight method. Confirms frequency, Genus total power, reg2reg delay, and area lead, as the paper found. This is your physics sanity check.

### 4.7 (Optional) Model comparison
- Repeat 4.4–4.5 for RandomForest, XGBoost, LightGBM to reproduce the paper's comparison and confirm the MLP wins on your data.

**Milestone 2:** a notebook that trains, hits the R² target, and produces the plots.

---

## Part 5 — The prediction interface

Reproduce the paper's "interactive tool": a small function/cell where you type in 18 synthesis numbers from a *new* Genus run and it prints the 8 predicted post-route values. Wrap it so it applies the same scaler and model. This is the deliverable a PD engineer would actually use day-to-day. Save the trained model + scalers to disk (`joblib`) so you don't retrain each time.

**Milestone 3:** paste synthesis numbers in → get post-route predictions out.

---

## Part 6 — Realistic risks & how we'll handle them (my honest read)

The paper is optimistic; here's what to watch:

1. **Small dataset → overfitting risk.** The paper's 147 rows / 26 columns is very small. Since we're generating our own data, the primary mitigation is **more designs and more rows** (targeting 15–20+ designs, hundreds of rows). Also: keep the model small (as the paper does) and use **k-fold cross-validation** for an honest accuracy estimate rather than trusting one 20% split.
2. **The paper's own weak spots:** it reports instance-count errors up to **-117%** and internal-power errors up to **-273%** on small designs — driven by underrepresentation in training data. Expect big misses on design types you have few examples of. Fix by adding more small-design rows.
3. **Data leakage / inconsistency:** the biggest practical danger is *inconsistent extraction* — e.g. reporting worst-corner power for some runs and typical for others. Lock the exact report commands and corners across every run.
4. **Reproducibility of the target definitions:** "route instance count" and "floorplan height/width" must be defined identically for **every** row. Document your exact `dbGet` queries.
5. **Predicting per-output vs. all-at-once:** the paper found the multi-output net less *stable*. If some outputs predict poorly, we can train separate models per output.
6. **Abstract says Min-Max scaling, code uses StandardScaler.** We'll follow the code (StandardScaler); it's a minor choice.

---

## Part 7 — Suggested order of execution

1. **Part 2** — set up Python env (30 min).
2. **Part 3, single design** — get one full Genus→Innovus run and hand-extract all 26 numbers; verify them. *(This de-risks everything.)*
3. **Part 4 with a tiny CSV** — build the whole ML notebook on even 10 rows so the pipeline works end-to-end.
4. **Part 3 automation** — script the sweep, generate the full dataset.
5. **Re-run Part 4/5** on the full data, tune, evaluate, add cross-validation.
6. **Part 6** — hunt overfitting, add data where errors are worst.
7. Optional: model comparison (4.7), extensions (timing/runtime/DRC prediction — the paper's "future work").

---

## Decisions made & current status

Settled:
- **Scope:** ML pipeline first, using synthetic sample data, then plug in real data. ✅ built.
- **Format:** Jupyter notebook (`postroute_prediction.ipynb`). ✅ built.
- **Toolchain / PDK:** Cadence Genus + Innovus on **sky130**. Extraction recipe in `SKY130_DATA_GUIDE.md`. ✅ documented.
- **Dataset scope:** not limited to the paper — targeting 15–20+ designs. `make_sample_data.py` generates a 900-row / 20-design synthetic set. ✅ built.
- **Version control:** pushed to GitHub (public, PDF excluded) — `postroute-ml-prediction`. ✅ done.

Done so far (all in the repo):
- `SETUP.md`, `requirements.txt` — environment
- `make_sample_data.py`, `dataset.csv` — synthetic data (20 designs, 900 rows)
- `postroute_prediction.ipynb` — full ML pipeline
- `SKY130_DATA_GUIDE.md` — real data generation recipe

Remaining / next up:
- Run `sudo apt install python3.12-venv python3-pip`, then `pip install -r requirements.txt`, and execute the notebook end-to-end to confirm.
- (Optional, offered) `extract_row.py` parser + `sweep.sh` to make real multi-design data generation turnkey.
- Generate the **real** sky130 dataset and replace `dataset.csv`.
