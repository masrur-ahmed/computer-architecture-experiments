# Experiment submissions

Two Computer Architecture experiments, each in its own folder with the task PDFs,
the code/evidence, and a compiled PDF report.

| Folder | Experiment | Report | Submit to |
|---|---|---|---|
| [`gpu-tpu-colab/`](gpu-tpu-colab/) | Comparing GPUs and TPUs on Google Colab (matmul, CNN, Gemma LoRA) | `gpu-tpu-colab/report/report.pdf` | Course Team (PDF + CSVs) |
| [`meltdown-spectre/`](meltdown-spectre/) | Meltdown and Spectre side-channel attacks on a bare-metal Intel laptop | `meltdown-spectre/report.pdf` | GitHub ([repo](https://github.com/masrur-ahmed/meltdown-spectre-lab)) |

## `gpu-tpu-colab/`

The full results package for the GPU/TPU experiment.

| Path | What it is |
|---|---|
| `assignment/` | The task PDF (`experiment-colab_gpu_tpu.pdf`) and the example report |
| `report/report.pdf` | The compiled report (+ `report.tex` source) |
| `notebooks/` | Clean notebooks and the four executed Colab runs |
| `results/*.csv` | The merged CSVs to submit; `results/raw/` holds per-run originals |
| `figures/`, `samples/` | Report figures and Gemma before/after samples |
| `scripts/build_submission.py` | Rebuilds the merged CSVs, tables and figures |
| `README.md` | Folder map, runs table, method, results, problems log |

Rebuild: `python submission/gpu-tpu-colab/scripts/build_submission.py`
(needs pandas, matplotlib, tabulate).

## `meltdown-spectre/`

The Meltdown and Spectre experiment, matching the GitHub repo.

| Path | What it is |
|---|---|
| `assignment/` | The task PDF (`experiment-meltdown-and-spectre.pdf`) and the example report |
| `report.pdf` | The compiled report (+ `report.tex` source) |
| `README.md` | The GitHub report (Markdown), same content |
| `screenshots/` | The four terminal screenshots |
| `logs/` | The nine raw output logs (environment, checker, Spectre, Meltdown) |

Result in brief: on an Intel i5-8265U (Whiskey Lake), **Spectre v1 was reproduced**
(16 of 34 secret bytes recovered at `-O0`), while **Meltdown was blocked in hardware** (`RDCL_NO`;
the apparent `kaslr` success was shown to be noise by the randomized `reliability`
test). Both the positive and the negative result are documented with screenshots and
logs.
