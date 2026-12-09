## Part 1 — peak achieved TFLOPS per device and mode (primary runs)

| device_kind   | mode         |   peak_tflops |   pct_peak |   first_call_s_max |
|:--------------|:-------------|--------------:|-----------:|-------------------:|
| TPU v5 lite   | bf16         |        177.96 |      90.34 |               0.89 |
| TPU v5 lite   | fp32-default |        157.17 |     nan    |               0.69 |
| TPU v5 lite   | fp32-highest |         31.03 |     nan    |               6.15 |
| Tesla T4      | bf16         |          5.92 |       9.11 |               0.29 |
| Tesla T4      | fp32-default |          4.74 |      58.52 |               1.98 |
| Tesla T4      | fp32-highest |          5.04 |      62.26 |               1.96 |

## Part 1 — numerical error vs float64 reference (n = 2048)

| device_kind   | mode         |   max_abs_err |   mean_abs_err |   rel_fro_err |
|:--------------|:-------------|--------------:|---------------:|--------------:|
| Tesla T4      | fp32-highest |   0.00050385  |    2.57187e-05 |   8.10212e-07 |
| Tesla T4      | fp32-default |   0.00050385  |    2.57187e-05 |   8.10212e-07 |
| Tesla T4      | bf16         |   0.89962     |    0.102401    |   0.00287459  |
| TPU v5 lite   | fp32-highest |   9.93502e-05 |    5.60327e-06 |   1.71628e-07 |
| TPU v5 lite   | fp32-default |   0.547703    |    0.0848213   |   0.00235124  |
| TPU v5 lite   | bf16         |   0.899335    |    0.102397    |   0.00287476  |

## Part 2 — CNN, 5 epochs CIFAR-10 (primary runs)

| device_kind   | dtype   |   batch |   compile_s |   step_ms |   epoch_s |   img_per_s |   test_acc |   usd_per_epoch |
|:--------------|:--------|--------:|------------:|----------:|----------:|------------:|-----------:|----------------:|
| Tesla T4      | fp32    |     128 |       6.519 |     3.128 |     1.22  |     40917.6 |      0.735 |             nan |
| Tesla T4      | fp32    |     512 |       4.825 |    11.773 |     1.142 |     43489.6 |      0.656 |             nan |
| Tesla T4      | bf16    |     128 |       4.152 |     3.14  |     1.225 |     40759.9 |      0.74  |             nan |
| Tesla T4      | bf16    |     512 |       5.917 |    11.99  |     1.163 |     42700.9 |      0.676 |             nan |
| TPU v5 lite   | fp32    |     128 |       4.836 |     3.965 |     1.546 |     32280.6 |      0.732 |             nan |
| TPU v5 lite   | fp32    |     512 |       4.414 |     5.545 |     0.538 |     92335.7 |      0.668 |             nan |
| TPU v5 lite   | bf16    |     128 |       4.935 |     3.964 |     1.546 |     32288   |      0.739 |             nan |
| TPU v5 lite   | bf16    |     512 |       6.049 |     4.65  |     0.451 |    110104   |      0.666 |             nan |

## Part 3 — Gemma 3 1B LoRA

| device_kind   | source   | role       |   step_ms |   epoch_s_no_compile |   first_step_s |   tokens_per_s |   peak_mem_gb |   final_loss |   gen_before_s |   gen_after_s |
|:--------------|:---------|:-----------|----------:|---------------------:|---------------:|---------------:|--------------:|-------------:|---------------:|--------------:|
| Tesla T4      | Colab    | primary    |    393.14 |               396.94 |          21.85 |         651.17 |          5.98 |         0.75 |           3.94 |          2.22 |
| TPU v5 lite   | Colab    | primary    |     19.75 |                19.78 |          32.2  |       12959.6  |          5.98 |         0.75 |           1.03 |          0.54 |
| Tesla T4      | Kaggle   | additional |    338.04 |               338.28 |          21.2  |         757.31 |          5.98 |         0.75 |           3.66 |          2.39 |
