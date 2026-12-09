# Comparing GPUs and TPUs on Google Colab — results package

Everything needed to write and submit the report: the notebooks (code), the executed runs, the merged
CSV files the assignment asks for, figures, Gemma samples, and a log of the problems hit and how each was fixed.

## Folder map

| Path | What it is |
|---|---|
| `notebooks/colab_gpu_tpu_benchmark.ipynb` | Parts 1–2 code (starter notebook + fixes listed below) |
| `notebooks/colab_gemma_lora_part3.ipynb` | Part 3 code: Google's *Fine-tune Gemma in Keras using LoRA* tutorial + timing/memory logging |
| `notebooks/executed/` | The four primary runs with all outputs (T4 and TPU v5e-1, Parts 1–2 and Part 3) |
| `notebooks/executed/additional/` | First T4 run (original starter) and the failed first TPU run (synthetic data) — evidence for *Problems* |
| `results/results_{matmul,precision,cnn,gemma}.csv` | **Merged CSVs to submit.** Columns `source` (Colab/Kaggle), `role` (primary/additional), `raw_file` |
| `results/summary_tables.md` | The tables below, generated from the merged CSVs |
| `results/raw/<platform>_<device>_<run>/` | Unmodified per-run CSVs; `raw/excluded/` holds the synthetic-data CNN run (not merged) |
| `figures/fig1_matmul_tflops.png` | Part 1: TFLOPS vs n, one panel per mode |
| `figures/fig2_cnn_throughput.png` | Part 2: images/s per configuration |
| `figures/fig3_gemma_lora.png` | Part 3: step time and generation time |
| `samples/` | Gemma responses before/after fine-tuning (TPU, T4, extra Kaggle T4) |
| `scripts/build_submission.py` | Rebuilds the merged CSVs, tables and figures from `results/raw/` |

Rebuild: `python submission/gpu-tpu-colab/scripts/build_submission.py` (needs pandas, matplotlib, tabulate).

## Runs

| Role | Run id | Device | Platform | Parts | Notes |
|---|---|---|---|---|---|
| primary | `Tesla_T4_20261207_071612` | T4 | Colab | 1, 2 | fixed notebook |
| primary | `TPU_v5_lite_20261207_080156` | TPU v5e-1 | Colab | 1, 2 | fixed notebook; CIFAR-10 real data |
| primary | `Tesla_T4_20261207_070219` | T4 | Colab | 3 | |
| primary | `TPU_v5_lite_20261207_070149` | TPU v5e-1 | Colab | 3 | |
| additional | `Tesla_T4_20261206_103850` | T4 | Colab | 1, 2 | original starter notebook; repeat T4 measurement |
| additional | `TPU_v5_lite_20261207_041238` | TPU v5e-1 | Colab | 1 | CNN rows used **synthetic** data → excluded |
| additional | `Tesla_T4_20261207_064207` | T4 (×2, one used) | Kaggle | 3 | second T4 measurement, ~15 % faster than Colab's |

Environment (primary runs): Colab runtime `release-colab-external-images_20261203-060057_RC00`, Python 3.13,
single device (`n_devices = 1`). T4: JAX/jaxlib 0.11.1, `[CudaDevice(id=0)]`. TPU: JAX/jaxlib 0.11.2, libtpu 0.0.50,
`[TpuDevice(id=0, coords=(0,0,0), core_on_chip=0)]`. Flax 0.12.12, Optax 0.2.9, Keras 3.16.0, KerasHub 0.34.0.

## Method (as implemented)

- **Matmul:** n ∈ {1024, 2048, 4096, 8192}; first call (trace + compile + run) timed separately; one extra warm-up;
  **median of 10** timed calls, each ended with `block_until_ready()`; TFLOPS = 2n³ / median time.
- **Precision check:** n = 2048, each mode compared with a float64 NumPy reference.
- **CNN:** 3-block CNN (Flax NNX), CIFAR-10, 5 epochs, fp32/bf16 × batch 128/512; dataset kept on the device and
  batches gathered inside the jitted step (isolates the accelerator from the CPU input pipeline); epoch 1 (compile) dropped,
  **median** of epochs 2–5.
- **Gemma LoRA:** `gemma3_instruct_1b`, LoRA rank 4, seq 256, batch 1, 1 epoch on 1,000 Dolly-15k examples, AdamW 5e-5,
  float32 (tutorial defaults); step times synchronised on the loss; first step (compile) reported separately; peak memory
  from JAX's allocator; generation with Top-K (k=5, seed 2), max length 256.

## Results

### Part 1 — peak achieved TFLOPS (primary runs)

| Device | Mode | Peak TFLOPS | % of peak | First call (max) |
|---|---|---:|---:|---:|
| TPU v5e-1 | bf16 | 178.0 | 90 % of 197 | 0.89 s |
| TPU v5e-1 | fp32-default | 157.2 | (80 % of the bf16 peak) | 0.69 s |
| TPU v5e-1 | fp32-highest | 31.0 | (16 % of the bf16 peak) | 6.15 s |
| T4 | bf16 | 5.9 | 9 % of 65 (fp16 tensor) | 0.29 s |
| T4 | fp32-default | 4.7 | 59 % of 8.1 | 1.98 s |
| T4 | fp32-highest | 5.0 | 62 % of 8.1 | 1.96 s |

The notebook has no fp32 peak for the TPU (`None`), so `pct_peak` is blank there; the bracketed figures are relative to
the bf16 peak. Small matrices are far from peak on the TPU (≈ 9–11 TFLOPS at n = 1024).

### Part 1 — error vs float64 (n = 2048)

| Device | fp32-highest | fp32-default | bf16 |
|---|---:|---:|---:|
| T4, relative Frobenius error | 8.1e-7 | 8.1e-7 | 2.9e-3 |
| TPU v5e-1, relative Frobenius error | 1.7e-7 | **2.4e-3** | 2.9e-3 |

On the TPU, `fp32-default` is a single bf16 pass (error ≈ bf16); on the T4 (no TF32) default equals highest.

### Part 2 — CNN, CIFAR-10, 5 epochs (primary runs)

| Device | dtype | batch | step (ms) | epoch (s) | images/s | test acc | compile (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| T4 | fp32 | 128 | 3.13 | 1.22 | 40,918 | 0.735 | 6.5 |
| T4 | fp32 | 512 | 11.77 | 1.14 | 43,490 | 0.656 | 4.8 |
| T4 | bf16 | 128 | 3.14 | 1.23 | 40,760 | 0.740 | 4.2 |
| T4 | bf16 | 512 | 11.99 | 1.16 | 42,701 | 0.676 | 5.9 |
| TPU v5e-1 | fp32 | 128 | 3.97 | 1.55 | 32,281 | 0.732 | 4.8 |
| TPU v5e-1 | fp32 | 512 | 5.55 | 0.54 | 92,336 | 0.668 | 4.4 |
| TPU v5e-1 | bf16 | 128 | 3.96 | 1.55 | 32,288 | 0.739 | 4.9 |
| TPU v5e-1 | bf16 | 512 | 4.65 | 0.45 | 110,104 | 0.666 | 6.0 |

The T4 is faster at batch 128; the TPU is 2.1–2.6× faster at batch 512. **Cost per epoch: not applicable.** Both runs used
Colab's free tier, whose *Resources* panel shows no compute-unit rate (free runtimes do not consume compute units), so
`usd_per_epoch` is blank. State this in the report; with a paid rate it would be `epoch_s / 3600 × CU/h × $0.10`.

### Part 3 — Gemma 3 1B LoRA (seq 256, batch 1, float32)

| Device | Step (ms) | Epoch w/o compile (s) | First step (s) | Tokens/s | Peak mem (GiB) | Final loss | Generate 256 tok, after (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| TPU v5e-1 (Colab) | 19.8 | 19.8 | 32.2 | 12,960 | 5.98 | 0.746 | 0.54 |
| T4 (Colab) | 393.1 | 396.9 | 21.8 | 651 | 5.98 | 0.746 | 2.22 |
| T4 (Kaggle, extra) | 338.0 | 338.3 | 21.2 | 757 | 5.98 | 0.747 | 2.39 |

Training is ≈ 20× faster on the TPU; generation only ≈ 4×. The CNN gap (0.8–2.6×) is far smaller: see the questions
in the notebooks. No memory reduction was needed (6 GiB of 14.6/15.7 GiB). Responses are in `samples/`; after fine-tuning
they become 1.5–6.5× shorter and plainer (Dolly style) on both devices.

## Problems encountered and fixes (for the report's *Problems* section)

1. **`ImportError: cannot import name 'BaseConfigContext' from 'flax.typing'`** (Colab, Part 1–2 import cell).
   Flax files from two versions were mixed. The final TPU run hit the same kind of mismatch
   (`cannot import name 'mutable_array' from 'jax._src.core'`) and the fix below repaired it automatically. Fix: the install cell now tests `from flax import nnx` in a
   fresh interpreter and, if it fails, reinstalls flax with jax/jaxlib pinned so JAX/libtpu are never changed.
2. **Duplicate result file.** `results_matmul.csv` was byte-identical to `results_matmul_T4.csv` (browser renamed the TPU
   download to `results_matmul (1).csv`). The duplicate was deleted; each raw run folder now holds exactly one run (the build script checks run ids).
3. **TPU CNN ran on synthetic data** (accuracy 0.10). Colab's TPU runtime has no TensorFlow and Keras defaults to the TF
   backend, so `import keras` failed and the loader silently fell back. Fix: `KERAS_BACKEND=jax` before importing Keras,
   and the notebook now stops instead of training on synthetic data. Run excluded (`results/raw/excluded/`).
4. **`Preset gemma3_instruct_1b has no config.json`.** KerasHub turns a Kaggle 403/401 into this message. Fix: the notebook
   probes Kaggle first and reports the real HTTP error.
5. **Gemma training at 28 s/step (7 h ETA).** JAX had fallen back to the CPU: `keras-hub` pulls in TensorFlow (via
   `tensorflow-text`), which was imported before JAX claimed the accelerator. Fix: initialise JAX first, hide GPUs/TPUs
   from TensorFlow, and stop if the platform is `cpu`.
6. **`ColabHTTPError: 403` downloading Gemma on Colab** although the Kaggle token had access. kagglehub routes downloads
   through Colab's model cache on Colab. Fix: `DISABLE_COLAB_CACHE=1` (download directly from Kaggle with the token).
7. **Kaggle TPU never attached.** Five attempts at TPU v5e-8 on Kaggle (CLI and editor) ran on a 4-vCPU CPU host with no
   TPU devices; TPU quota stayed at 0. TPU runs were done on Colab; one extra T4 Gemma run was done on Kaggle.

## Report

The completed report is `report/report.pdf` (source `report/report.tex`): Environment, Method, Problems and fixes,
Results with the three figures, and an Analysis that answers the questions printed after Parts 1, 2 and 3 and connects
to Wang, Wei & Brooks (2019). Cost per epoch is marked n/a (free tier, no compute-unit rate shown). Before submitting,
read the Analysis through and adjust any wording you'd phrase differently.
