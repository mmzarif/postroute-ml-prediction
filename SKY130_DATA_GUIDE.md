# Sky130 Data Generation Guide

How to produce the **real** `dataset.csv` using Genus + Innovus on the SkyWater
sky130 PDK. Goal: one CSV row per `(design, configuration)` run, with the 26
columns the notebook expects. This is your domain — the notes below are about
*organizing the sweep* and *extracting consistent numbers*, not teaching you PD.

---

## 1. Recommended open RTL designs

We are **not** limited to the paper's 7 designs — more designs and more configs
make a better model. Aim for **15-20+ distinct designs** spanning tiny → large.
All below synthesize to sky130 and are permissively licensed. Group them by size
so the model sees the full range (the paper's worst errors, -117% and -273%,
came from size classes with too few training examples).

### Tiny / small peripherals (cheap rows, fill out the low end)
| Design | Where |
|---|---|
| UART | github.com/alexforencich/verilog-uart, opencores |
| SPI master/slave | opencores, various |
| I2C controller | github.com/alexforencich, opencores |
| GPIO / PWM | trivial to write or from any SoC periph set |
| Sync & async FIFO | github.com/alexforencich/verilog-* ; easy to parameterize (adds many rows via depth/width) |
| CRC generator | secworks, opencores |

### Small–medium arithmetic / DSP
| Design | Where |
|---|---|
| Wallace-tree / array multiplier | easy to generate at several bit-widths |
| FIR filter | github.com/... DSP cores; sweep taps for more rows |
| DCT / FFT block | opencores DSP |
| FPU (add/mul) | Berkeley hardfloat (github.com/ucb-bar/berkeley-hardfloat) |

### Medium crypto / cores
| Design | Where |
|---|---|
| SHA-256 | github.com/secworks/sha256 |
| AES-128 | github.com/secworks/aes, tiny-aes |
| PicoRV32 (RISC-V) | github.com/YosysHQ/picorv32 |
| Ibex (RISC-V) | github.com/lowRISC/ibex |

### Large integration (anchor the high end)
| Design | Where |
|---|---|
| AES-256 | secworks/aes variants |
| JPEG encoder | opencores |
| RISC-V + D-cache | rocket-chip / Ibex + cache |
| Small SoC (core + bus + periphs) | LiteX-generated, or OpenROAD `designs/` |

The **[OpenROAD-flow-scripts](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts)**
repo bundles many of these already wired for sky130 (`designs/sky130hd/`) —
even if you run Cadence, it's the fastest source of ready RTL + constraints +
floorplan defs to adapt. **[LiteX](https://github.com/enjoy-digital/litex)** can
generate arbitrarily many distinct SoC configurations, a great way to scale up
the dataset.

> **Two ways to grow the dataset:** (1) more *designs* — the bigger lever for
> generalization; (2) more *configs per design* (§2) — cheaper but correlated
> rows. Prefer adding designs when you can. Parameterizable designs (FIFO depth,
> multiplier width, filter taps) give distinct-enough rows almost for free.

---

## 2. The configuration sweep (how you get many rows per design)

The paper got ~21 configs per design. You generate configs by sweeping knobs
that you already control in your SDC / floorplan setup. A practical matrix:

| Knob | Suggested values | Row multiplier |
|---|---|---|
| Target clock frequency | 100, 200, 350, 500, 800 MHz (skip infeasible ones per design) | ×5 |
| Target utilization | 60%, 70%, 80% | ×3 |
| I/O delay (% of period) | 10%, 20%, 30% | ×3 |

Full cross = 5×3×3 = 45 configs/design; keep the feasible subset (some designs
won't close at 800 MHz — that's fine, just drop those runs). Even 15-20 valid
configs per design across 7 designs gets you to ~140 rows.

**Optional extra knobs for more diversity:** aspect ratio, max routing layer,
target library (HD vs HS/LS cells if you have them), effort level.

---

## 3. Directory / automation structure

```
project/
  rtl/<design>/...                 # the RTL
  configs/<design>/<cfg_id>.tcl    # per-run: freq, util, io_delay values
  scripts/
    run_genus.tcl                  # synthesis + report extraction
    run_innovus.tcl                # PnR + report extraction
    extract_row.py                 # parse both reports -> one CSV row
    sweep.sh                       # loop over designs x configs, call the above
  work/<design>/<cfg_id>/          # per-run outputs (reports, DEF, logs)
  dataset.csv                      # appended one row per finished run
```

**`sweep.sh` logic (pseudocode):**
```bash
for design in picorv32 aes fifo spi sha256 ...; do
  for cfg in configs/$design/*.tcl; do
    workdir=work/$design/$(basename $cfg .tcl)
    genus   -f scripts/run_genus.tcl   -log $workdir/genus.log   # reads $design,$cfg
    innovus -f scripts/run_innovus.tcl -log $workdir/innovus.log
    python3 scripts/extract_row.py $workdir >> dataset.csv
  done
done
```
Have `extract_row.py` write the header once (if the file is empty) then append.

---

## 4. Exactly what to extract, and from where

**Golden rule: extract every number the SAME way for every run.** Fix the
corner, the report options, and the definitions once, then never change them —
inconsistent extraction is the #1 way to poison an ML dataset.

### The 18 inputs (from Genus, post-synthesis)

| Column | Source | Notes |
|---|---|---|
| `pdk` | constant | `sky130` (string). |
| `freq_mhz` | your config | Record the value you set, not a report. |
| `io_delay_pct` | your config | The % you used for set_input/output_delay. |
| `reg2reg_ps`, `reg2out_ps`, `in2reg_ps`, `in2out_ps` | `report_timing` per **path group** | Define 4 path groups; record path delay (ps) of the representative/worst path each. See §5. |
| `leak_pow_mw`, `int_pow_mw`, `sw_pow_mw`, `tot_pow_mw` | `report_power` | Same units (mW) every time — convert if the report is in W. |
| `area_um2` | `report_area` | Total cell/design area. |
| `inst_count` | `report_area` / `report_gates` | Total instances. |
| `seq_inst_count` | `report_gates` | Sequential (flop/latch) instances. |
| `fp_util_pct` | your config | Target utilization you set. |
| `top_metal`, `bot_metal`, `total_layers` | your routing constraints | From your LEF/route setup for sky130 (e.g. met5..met1). |

### The 8 outputs (from Innovus, post-route)

| Column | Source | Notes |
|---|---|---|
| `pr_fp_height_um`, `pr_fp_width_um` | `dbGet top.fPlan.box` | Returns `{llx lly urx ury}`; width = urx-llx, height = ury-lly. Pick core or die box — and use the SAME one every run. |
| `pr_leak_mw`, `pr_int_mw`, `pr_sw_mw`, `pr_tot_mw` | `report_power` (post-route) | Same units and corner as the Genus power. |
| `pr_inst_count` | design summary / `dbGet -p2 top.insts .name -u` count | Total instances after PnR (includes added buffers/CTS cells). |
| `route_inst_count` | **you must define this precisely** | The paper is vague. Reasonable choice: number of routed nets, or instances touched by routing. Pick ONE definition, document it, keep it constant. |

### Genus TCL sketch (`run_genus.tcl`)
```tcl
# ... read_libs, read_hdl, elaborate, read_sdc (freq + io delays from config) ...
syn_generic; syn_map; syn_opt

report_power  > $env(WORKDIR)/genus_power.rpt
report_area   > $env(WORKDIR)/genus_area.rpt
report_gates  > $env(WORKDIR)/genus_gates.rpt

# 4 path-group timing reports (see §5)
report_timing -path_group reg2reg > $env(WORKDIR)/t_reg2reg.rpt
report_timing -path_group reg2out > $env(WORKDIR)/t_reg2out.rpt
report_timing -path_group in2reg  > $env(WORKDIR)/t_in2reg.rpt
report_timing -path_group in2out  > $env(WORKDIR)/t_in2out.rpt
```

### Innovus TCL sketch (`run_innovus.tcl`)
```tcl
# ... init_design, floorPlan -util <util>, place, CTS, route ...
set box [dbGet top.fPlan.box]      ;# {llx lly urx ury}
set w [expr {[lindex $box 2]-[lindex $box 0]}]
set h [expr {[lindex $box 3]-[lindex $box 1]}]
puts "FP_WIDTH_UM $w"
puts "FP_HEIGHT_UM $h"

report_power > $env(WORKDIR)/innovus_power.rpt
puts "PR_INST_COUNT [llength [dbGet -p2 top.insts .name]]"
# route_inst_count: your chosen, documented definition, e.g.:
puts "ROUTE_INST_COUNT [llength [dbGet top.nets]]"
```
> Command names/flags vary by tool version and your flow. Confirm each against
> one design, verify the numbers by hand, then lock them in.

---

## 5. Defining the four timing path groups

These are the classic four, matching the paper's `reg2reg/reg2out/in2reg/in2out`:

```tcl
# Genus (syntax varies; concept is the same in Innovus timing)
group_path -name reg2reg -from [all_registers] -to [all_registers]
group_path -name in2reg  -from [all_inputs]    -to [all_registers]
group_path -name reg2out -from [all_registers] -to [all_outputs]
group_path -name in2out  -from [all_inputs]    -to [all_outputs]
```
For each group, record ONE consistent number — recommended: the **worst path
delay** (arrival/data path, in ps). Same choice for all runs.

---

## 6. Wiring into the ML pipeline

`extract_row.py` parses the `.rpt` files + the `puts` lines, assembles the 26
values in the **exact header order** used by `make_sample_data.py` /
`postroute_prediction.ipynb`, and appends a line to `dataset.csv`.

Once real `dataset.csv` exists:
1. Delete or ignore the synthetic one (or keep a backup).
2. Open `postroute_prediction.ipynb`, run all cells unchanged.
3. Trust **section 11 (cross-validation)** over section 8 for the real accuracy.

---

## 7. Data-quality checklist (before trusting any model)

- [ ] Every run used the same power corner and units.
- [ ] Every `route_inst_count` uses the one documented definition.
- [ ] Floorplan box is core-vs-die consistently across all rows.
- [ ] Failed / non-converging runs are dropped, not recorded as zeros.
- [ ] No blank cells; instance counts are integers; powers in mW.
- [ ] At least a handful of examples of each design size (avoid the paper's
      small-design blow-ups).
- [ ] Spot-check 3-4 rows by re-opening the reports by hand.
