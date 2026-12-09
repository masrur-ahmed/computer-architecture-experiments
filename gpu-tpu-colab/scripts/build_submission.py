"""Merge the per-run CSVs into one file per experiment and draw the report figures.

Run from the experiment-assignments folder:
    python submission/gpu-tpu-colab/scripts/build_submission.py
Inputs are the raw per-run CSVs copied into submission/gpu-tpu-colab/results/raw/<run>/; outputs go to
submission/gpu-tpu-colab/results/*.csv and submission/gpu-tpu-colab/figures/*.png.
"""
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RAW, RES, FIG = ROOT / "results" / "raw", ROOT / "results", ROOT / "figures"

# run folder -> (source platform, role in the report)
RUNS = {
    "colab_T4_20261207_071612":     ("Colab", "primary"),
    "colab_TPUv5e_20261207_080156": ("Colab", "primary"),
    "colab_T4_20261207_070219":     ("Colab", "primary"),      # Part 3 T4
    "colab_TPUv5e_20261207_070149": ("Colab", "primary"),      # Part 3 TPU
    "colab_T4_20261206_103850":     ("Colab", "additional"),   # first T4 run, original starter notebook
    "colab_TPUv5e_20261207_041238": ("Colab", "additional"),   # first TPU run (its CNN rows were synthetic: excluded)
    "kaggle_T4_20261207_064207":    ("Kaggle", "additional"),  # Part 3 T4 on Kaggle
}

def merge(kind):
    frames = []
    for run, (src, role) in RUNS.items():
        p = RAW / run / f"results_{kind}.csv"
        if p.exists():
            frames.append(pd.read_csv(p).assign(source=src, role=role, raw_file=f"raw/{run}/results_{kind}.csv"))
    df = pd.concat(frames, ignore_index=True)
    df.to_csv(RES / f"results_{kind}.csv", index=False)
    return df

mm, cnn, prec, gem = (merge(k) for k in ("matmul", "cnn", "precision", "gemma"))
assert (cnn.data == "cifar10").all(), "synthetic CNN rows must not be merged"

# ---- figure style: light surface, recessive grid, text in text inks, series colour = device ----
TXT, TXT2, GRID = "#191919", "#666666", "#e6e6e6"
COLOR = {"TPU v5 lite": "#257de0", "Tesla T4": "#f47230"}          # categorical slots 1, 2
LABEL = {"TPU v5 lite": "TPU v5e-1", "Tesla T4": "T4"}
plt.rcParams.update({"font.size": 10, "text.color": TXT, "axes.labelcolor": TXT2, "axes.edgecolor": GRID,
                     "xtick.color": TXT2, "ytick.color": TXT2, "axes.grid": True, "grid.color": GRID,
                     "grid.linewidth": 0.8, "axes.axisbelow": True, "axes.spines.top": False,
                     "axes.spines.right": False, "legend.frameon": False, "savefig.dpi": 200})

# Figure 1: matmul throughput vs n, one panel per numeric mode (primary runs)
p = mm[mm.role == "primary"]
modes = ["fp32-highest", "fp32-default", "bf16"]
fig, axes = plt.subplots(1, 3, figsize=(11, 3.6), sharey=True)
for ax, mode in zip(axes, modes):
    for dev in COLOR:
        g = p[(p.device_kind == dev) & (p["mode"] == mode)].sort_values("n")
        ax.plot(g.n, g.tflops, color=COLOR[dev], lw=2, marker="o", ms=6, label=LABEL[dev])
        ax.annotate(f"{g.tflops.iloc[-1]:.0f}", (g.n.iloc[-1], g.tflops.iloc[-1]), xytext=(6, 0),
                    textcoords="offset points", va="center", color=TXT, fontsize=9)
    ax.set(xscale="log", yscale="log", title=mode, xlabel="matrix size n")
    ax.set_xticks([1024, 2048, 4096, 8192], ["1024", "2048", "4096", "8192"])
    ax.set_xlim(800, 13000)
axes[0].set_ylabel("achieved TFLOPS (log)")
axes[0].legend(loc="upper left")
fig.suptitle("Part 1 — matmul throughput (median of 10 timed calls, compile excluded)", x=0.01, ha="left")
fig.tight_layout(); fig.savefig(FIG / "fig1_matmul_tflops.png"); plt.close(fig)

# Figure 2: CNN training throughput per configuration (primary runs)
c = cnn[cnn.role == "primary"].copy()
configs = [("fp32", 128), ("fp32", 512), ("bf16", 128), ("bf16", 512)]
fig, ax = plt.subplots(figsize=(8, 3.8))
y = np.arange(len(configs)); h = 0.38
for i, dev in enumerate(COLOR):
    vals = [c[(c.device_kind == dev) & (c.dtype == d) & (c.batch == b)].img_per_s.iloc[0] for d, b in configs]
    bars = ax.barh(y + (i - 0.5) * (h + 0.02), vals, height=h, color=COLOR[dev], label=LABEL[dev])
    for bar, v in zip(bars, vals):
        ax.annotate(f"{v/1000:.1f}k", (v, bar.get_y() + bar.get_height() / 2), xytext=(4, 0),
                    textcoords="offset points", va="center", fontsize=9, color=TXT)
ax.set_yticks(y, [f"{d}, batch {b}" for d, b in configs]); ax.invert_yaxis()
ax.set_xlabel("training images / second (steady state, CIFAR-10)")
ax.grid(axis="y", visible=False); ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=2)
ax.set_title("Part 2 — CNN training throughput", loc="left")
fig.tight_layout(); fig.savefig(FIG / "fig2_cnn_throughput.png"); plt.close(fig)

# Figure 3: Gemma LoRA, training step time and generation time (all three runs)
gm = gem.copy()
gm["name"] = gm.device_kind.map(LABEL) + " (" + gm.source + ")" + np.where(gm.role == "additional", ", extra run", "")
gm["order"] = gm.role.map({"primary": 0, "additional": 1}) * 10 + (gm.platform == "gpu")
gm = gm.sort_values("order")
fig, axes = plt.subplots(1, 2, figsize=(10, 2.9))
for ax, col, xlabel, fmt in ((axes[0], "step_ms", "training step time, ms (lower is better)", "{:.0f} ms"),
                             (axes[1], "gen_after_s", "generate 256 tokens, s (lower is better)", "{:.2f} s")):
    bars = ax.barh(gm.name, gm[col], height=0.6, color=[COLOR[d] for d in gm.device_kind])
    for bar, v in zip(bars, gm[col]):
        ax.annotate(fmt.format(v), (v, bar.get_y() + bar.get_height() / 2), xytext=(4, 0),
                    textcoords="offset points", va="center", fontsize=9, color=TXT)
    ax.set_xlabel(xlabel); ax.grid(axis="y", visible=False); ax.invert_yaxis()
    ax.set_xlim(0, gm[col].max() * 1.25)
axes[1].set_yticklabels([])
fig.suptitle("Part 3 — Gemma 3 1B LoRA fine-tuning (seq 256, batch 1)", x=0.01, ha="left")
fig.tight_layout(); fig.savefig(FIG / "fig3_gemma_lora.png"); plt.close(fig)

# Summary tables for the README / report
def md(df):
    return df.to_markdown(index=False)

t1 = (p.groupby(["device_kind", "mode"]).agg(peak_tflops=("tflops", "max"), pct_peak=("pct_peak", "max"),
                                             first_call_s_max=("first_call_s", "max")).round(2).reset_index())
t_prec = prec[prec.role == "primary"][["device_kind", "mode", "max_abs_err", "mean_abs_err", "rel_fro_err"]]
t2 = c[["device_kind", "dtype", "batch", "compile_s", "step_ms", "epoch_s", "img_per_s", "test_acc", "usd_per_epoch"]].round(3)
t3 = gem[["device_kind", "source", "role", "step_ms", "epoch_s_no_compile", "first_step_s", "tokens_per_s",
          "peak_mem_gb", "final_loss", "gen_before_s", "gen_after_s"]].round(2)
(RES / "summary_tables.md").write_text(
    "## Part 1 — peak achieved TFLOPS per device and mode (primary runs)\n\n" + md(t1) +
    "\n\n## Part 1 — numerical error vs float64 reference (n = 2048)\n\n" + md(t_prec) +
    "\n\n## Part 2 — CNN, 5 epochs CIFAR-10 (primary runs)\n\n" + md(t2) +
    "\n\n## Part 3 — Gemma 3 1B LoRA\n\n" + md(t3) + "\n")
print(open(RES / "summary_tables.md").read())
