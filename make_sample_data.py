"""
make_sample_data.py
--------------------
Generates a PLACEHOLDER dataset.csv that matches the 26 columns of the paper
(18 synthesis inputs + 8 post-route outputs), so the ML notebook runs
end-to-end before you have real Genus/Innovus data.

The numbers are SYNTHETIC but built to be *physically plausible and correlated*
(post-route values are derived from the synthesis values plus realistic scatter),
so the model actually learns something and you see R^2 in a believable range.

>>> REPLACE THIS FILE'S OUTPUT WITH YOUR REAL dataset.csv ONCE YOU HAVE IT. <<<
The column names here are the contract your Genus/Innovus extraction must match.

Uses only the Python standard library (no numpy needed) so it runs even before
you install the ML packages.
"""

import csv
import math
import random

random.seed(42)  # reproducible

# ----- Designs, each with a rough size scale (relative gate count) -----
# We are NOT limited to the paper's 7 designs. This mirrors the expanded,
# diverse open-RTL set recommended in SKY130_DATA_GUIDE.md so the synthetic
# dataset spans tiny -> large, which is what makes the model generalize.
# scale ~ relative gate count; drives area, instances, power.
DESIGNS = {
    "uart":       0.06,   # tiny peripheral
    "spi":        0.08,   # tiny peripheral
    "i2c":        0.09,   # tiny peripheral
    "fifo_sync":  0.05,   # tiny
    "fifo_async": 0.12,   # small
    "gpio":       0.07,   # tiny
    "pwm":        0.06,   # tiny
    "crc":        0.10,   # small
    "mult_wallace": 0.30, # small-medium arithmetic
    "fpu":        0.80,   # medium arithmetic
    "sha256":     0.55,   # medium crypto pipeline
    "aes128":     1.40,   # medium-large crypto
    "picorv32":   1.00,   # medium RISC-V core
    "ibex":       1.80,   # medium-large RISC-V core
    "dct":        0.70,   # medium DSP
    "fir_filter": 0.35,   # small-medium DSP
    "jpeg_enc":   3.50,   # large
    "aes256":     2.60,   # large crypto
    "riscv_dcache": 2.20, # large memory-ish
    "big_soc":    6.00,   # very large integration
}

PDKS = ["sky130"]          # single PDK here; real data may have more nodes
FREQS = [100, 200, 350, 500, 800]   # MHz sweep
UTILS = [60, 70, 80]                # target utilization % sweep
IO_DELAY_PCTS = [10, 20, 30]        # input/output delay as % of clock period

HEADER = [
    # ---- 18 synthesis inputs ----
    "pdk", "freq_mhz", "io_delay_pct",
    "reg2reg_ps", "reg2out_ps", "in2reg_ps", "in2out_ps",
    "leak_pow_mw", "int_pow_mw", "sw_pow_mw", "tot_pow_mw",
    "area_um2", "inst_count", "seq_inst_count",
    "fp_util_pct", "top_metal", "bot_metal", "total_layers",
    # ---- 8 post-route outputs ----
    "pr_fp_height_um", "pr_fp_width_um",
    "pr_leak_mw", "pr_int_mw", "pr_sw_mw", "pr_tot_mw",
    "pr_inst_count", "route_inst_count",
]


def jitter(x, frac):
    """Multiply x by a random factor within +/- frac (physical scatter)."""
    return x * (1.0 + random.uniform(-frac, frac))


def make_row(design, scale, freq, util, io_pct):
    period_ns = 1000.0 / freq  # clock period in ns

    # ---- synthesis-stage inputs (roughly physical) ----
    # tighter clock (higher freq) -> smaller slack -> arcs sized near the period
    reg2reg = jitter(period_ns * 1000 * 0.55, 0.15)   # ps, ~55% of period
    reg2out = jitter(period_ns * 1000 * 0.35, 0.20)
    in2reg  = jitter(period_ns * 1000 * 0.30, 0.20)
    in2out  = jitter(period_ns * 1000 * 0.45, 0.20)

    inst_count = int(jitter(20000 * scale, 0.10)) + 500
    seq_inst_count = int(inst_count * jitter(0.18, 0.15))
    area_um2 = jitter(inst_count * 4.5, 0.10)  # ~um^2 per cell on sky130-ish

    # power grows with size and frequency; leakage ~ area, dynamic ~ area*freq
    leak = jitter(area_um2 * 1.2e-6, 0.15)                     # mW
    switch = jitter(area_um2 * freq * 2.2e-8, 0.15)            # mW
    internal = jitter(area_um2 * freq * 2.8e-8, 0.15)          # mW
    total = leak + switch + internal

    top_metal, bot_metal = 5, 1
    total_layers = 5

    # ---- post-route outputs, DERIVED from synthesis + realistic effects ----
    # PnR adds cells (buffers, CTS, spare) -> instance count grows ~8-25%
    growth = jitter(1.15, 0.08)
    pr_inst = int(inst_count * growth)
    route_inst = int(pr_inst * jitter(1.02, 0.05))

    # die area from cells / utilization; make it squarish with mild aspect scatter
    core_area = (area_um2 * growth) / (util / 100.0)
    aspect = jitter(1.0, 0.15)
    height = math.sqrt(core_area / aspect)
    width = core_area / height

    # post-route power tracks synthesis power but rises (real caps, longer nets)
    pr_leak = jitter(leak * 1.05, 0.10)
    pr_switch = jitter(switch * 1.20, 0.15)   # routing caps raise switching most
    pr_internal = jitter(internal * 1.10, 0.15)
    pr_total = pr_leak + pr_switch + pr_internal

    return [
        "sky130", freq, io_pct,
        round(reg2reg, 1), round(reg2out, 1), round(in2reg, 1), round(in2out, 1),
        round(leak, 6), round(internal, 4), round(switch, 4), round(total, 4),
        round(area_um2, 2), inst_count, seq_inst_count,
        util, top_metal, bot_metal, total_layers,
        round(height, 2), round(width, 2),
        round(pr_leak, 6), round(pr_internal, 4), round(pr_switch, 4), round(pr_total, 4),
        pr_inst, route_inst,
    ]


def main():
    import sys
    # Full sweep = len(DESIGNS) * 5 freqs * 3 utils * 3 io_delays.
    # Optional CLI arg caps the number of rows; default = use the whole sweep.
    combos = [(d, s, f, u, io)
              for d, s in DESIGNS.items()
              for f in FREQS for u in UTILS for io in IO_DELAY_PCTS]
    random.shuffle(combos)

    if len(sys.argv) > 1:
        combos = combos[:int(sys.argv[1])]

    rows = [make_row(*c) for c in combos]

    with open("dataset.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(rows)
    print(f"Wrote dataset.csv with {len(rows)} rows and {len(HEADER)} columns "
          f"(from {len(DESIGNS)} designs).")


if __name__ == "__main__":
    main()
