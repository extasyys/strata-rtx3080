# Benchmark tables

Stock refers to the original engine executable. Both sides use the GPU settings active at test time. The process is the sampling unit. A block runs each arm once in seeded order. The next block reverses that order. Each process starts a fresh local server and discards one warmup. Decode includes reasoning. Effective throughput divides generated tokens by elapsed request time. Text throughput counts retokenized answer text only. It excludes tool arguments. A zero is expected on thinking-only workloads.

Request durations include prompt processing and the complete streamed reply. They exclude loading the engine. First event and gap statistics measure client-visible payloads. Server-side speculative bursts can produce several events at essentially the same instant. Device counters are sampled estimates. PCIe includes other GPU users. Read volume is process I/O. RAM is the engine working set and VRAM is device-wide. Peak values are maxima over the measured runs. Deltas are means of paired percentage changes with percentile bootstrap intervals where at least four pairs exist. Lower is better for time and latency. Each table links to all process rows and the larger breakdown. See [method and limitations](../REPRODUCE.md).

## dailyfixedp

6 blocks · partial memory · 4096 token cap · [processes](dailyfixedp.csv) · [all metrics](dailyfixedp.json)

| Arm | Runs | Decode median | Min–max | Variance | Effective median | Text median | Sweep s median | Worst s | First ms¹ | Payload p50/95/99 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock | 6 | 165.53 | 135.53–177.75 | 285.01 | 160.24 | 80.01 | 39.21 | 45.96 | 272.29 | 0.06/16.22/21.71 |
| Split | 6 | 178.02 | 172.94–180.68 | 11.59 | 172.86 | 80.79 | 41.04 | 44.41 | 267.87 | 0.05/14.62/20.28 |

¹ Median of the per-process mean first-event latency. The three gap figures are medians of the corresponding per-process percentiles.

| Arm | Generated | New prompt | Reused | Prompt t/s | Hit %² | Draft % | RAM MiB | VRAM MiB | Host read MiB³ | Hard faults³ | GPU % | PCIe RX GiB³ | TX GiB³ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock | 37851 | 2814 | 1368 | 398.2 | 84.96 | 71.73 | 9,766 | 9,867 | 388 | 0 | 94.1 | 120.4 | 79.6 |
| Split | 41837 | 2814 | 1368 | 412.0 | 85.02 | 73.00 | 9,804 | 9,840 | 415 | 0 | 93.7 | 127.4 | 81.3 |

² Mean logged request hit rate. The engine counts additional directly fetched experts separately. ³ Median per process. Generated, new and reused counts are pooled totals. Prompt throughput divides newly processed tokens by prefill time, and draft rate pools accepted and offered drafts.

| Arm vs first | Paired decode % | Effective % | Wall % | P99 % | Matches incl. reasoning | Same cache slots |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Split | 10.39 [2.93, 19.06] | 10.48 [3.22, 18.80] | 1.18 [-9.98, 11.66] | -10.64 [-23.42, 0.49] | 7/30 | 30/30 |

As a sensitivity check, two-sided sign-flip probabilities on paired log ratios are decode 0.0312, effective 0.0312, wall_s 1.0000. The small samples, reversed order within neighboring pairs and large storage swings limit inference. These are exploratory checks without a multiple-testing adjustment.

| Case and arm | Prompt read t/s | Decode t/s | Effective t/s | Wall ms | Worst ms | First ms | Reused | P50/95/99 ms | Draft % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| daily-code · Stock | 211.15 | 162.09 | 158.79 | 13,399.07 | 15,367.83 | 278.31 | 0.00 | 0.04/18.12/24.87 | 78.79 |
| daily-code · Split | 227.79 | 181.30 | 177.42 | 12,990.30 | 13,043.70 | 269.51 | 0.00 | 0.04/16.21/21.98 | 79.04 |
| daily-reason · Stock | 388.73 | 186.04 | 181.92 | 11,221.54 | 15,021.92 | 269.57 | 0.00 | 0.04/15.00/18.87 | 80.81 |
| daily-reason · Split | 409.60 | 192.68 | 188.83 | 14,636.92 | 17,094.61 | 257.13 | 0.00 | 0.04/13.68/16.66 | 79.02 |
| daily-lt · Stock | 370.08 | 157.99 | 155.39 | 14,048.23 | 18,284.33 | 232.34 | 0.00 | 8.94/13.31/16.72 | 56.45 |
| daily-lt · Split | 360.12 | 159.53 | 156.77 | 13,116.46 | 13,611.58 | 232.25 | 0.00 | 8.74/13.24/16.73 | 57.74 |
| tool · Stock | 716.70 | 118.49 | 58.56 | 563.57 | 690.06 | 381.12 | 0.00 | 0.06/75.15/82.65 | 95.12 |
| tool · Split | 730.04 | 125.95 | 60.65 | 544.10 | 565.01 | 370.74 | 0.00 | 0.07/67.39/75.11 | 95.45 |
| step2 · Stock | 291.55 | 117.40 | 54.25 | 378.27 | 426.90 | 203.87 | 228.00 | 0.06/23.80/24.23 | 80.62 |
| step2 · Split | 283.31 | 113.07 | 54.01 | 380.44 | 428.67 | 209.04 | 228.00 | 0.07/23.91/25.80 | 80.62 |

Each case row shows medians except for the worst observed completion time. The larger JSON contains the sample variances, minima and maxima for every reported case.

## finish

4 blocks · auto memory · 8192 token cap · [processes](finish.csv) · [all metrics](finish.json)

| Arm | Runs | Decode median | Min–max | Variance | Effective median | Text median | Sweep s median | Worst s | First ms¹ | Payload p50/95/99 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock | 4 | 179.57 | 155.22–201.00 | 615.53 | 175.03 | 93.73 | 44.43 | 63.15 | 255.00 | 3.82/12.34/18.55 |
| Split | 4 | 194.16 | 192.06–197.07 | 4.24 | 190.23 | 92.80 | 48.44 | 50.84 | 224.78 | 0.07/11.64/13.04 |

¹ Median of the per-process mean first-event latency. The three gap figures are medians of the corresponding per-process percentiles.

| Arm | Generated | New prompt | Reused | Prompt t/s | Hit %² | Draft % | RAM MiB | VRAM MiB | Host read MiB³ | Hard faults³ | GPU % | PCIe RX GiB³ | TX GiB³ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock | 32549 | 1916 | 876 | 430.7 | 85.98 | 69.03 | 16,546 | 9,623 | 473 | 6 | 97.7 | 104.1 | 16.3 |
| Split | 37086 | 1880 | 912 | 485.2 | 85.77 | 70.18 | 16,492 | 9,631 | 535 | 0 | 96.9 | 119.5 | 18.3 |

² Mean logged request hit rate. The engine counts additional directly fetched experts separately. ³ Median per process. Generated, new and reused counts are pooled totals. Prompt throughput divides newly processed tokens by prefill time, and draft rate pools accepted and offered drafts.

| Arm vs first | Paired decode % | Effective % | Wall % | P99 % | Matches incl. reasoning | Same cache slots |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Split | 10.19 [-2.31, 22.69] | 10.57 [-1.87, 23.01] | 5.81 [-11.56, 20.98] | -33.09 [-64.62, -1.55] | 3/20 | 0/20 |

As a sensitivity check, two-sided sign-flip probabilities on paired log ratios are decode 0.5000, effective 0.5000, wall_s 0.6250. The small samples, reversed order within neighboring pairs and large storage swings limit inference. These are exploratory checks without a multiple-testing adjustment.

| Case and arm | Prompt read t/s | Decode t/s | Effective t/s | Wall ms | Worst ms | First ms | Reused | P50/95/99 ms | Draft % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| daily-code · Stock | 246.70 | 191.34 | 186.61 | 10,499.89 | 14,615.91 | 261.16 | 0.00 | 0.04/14.33/19.95 | 77.98 |
| daily-code · Split | 287.21 | 211.87 | 206.64 | 8,614.41 | 9,993.52 | 211.99 | 0.00 | 0.04/12.24/13.75 | 81.12 |
| daily-reason · Stock | 412.25 | 196.03 | 191.33 | 9,971.29 | 12,173.11 | 256.71 | 0.00 | 0.04/12.11/16.21 | 79.81 |
| daily-reason · Split | 482.10 | 218.13 | 213.00 | 10,007.45 | 10,428.65 | 224.66 | 0.00 | 0.04/11.39/12.20 | 81.57 |
| lt-finish · Stock | 366.93 | 184.23 | 182.28 | 23,455.66 | 37,570.48 | 216.95 | 0.00 | 7.95/11.58/12.91 | 61.33 |
| lt-finish · Split | 422.54 | 182.52 | 181.31 | 29,580.51 | 30,665.59 | 203.06 | 0.00 | 8.20/11.52/12.97 | 62.74 |
| tool · Stock | 813.29 | 170.88 | 77.48 | 452.42 | 539.45 | 301.63 | 0.00 | 0.07/50.31/57.02 | 83.41 |
| tool · Split | 834.04 | 197.02 | 78.24 | 421.78 | 466.31 | 309.71 | 0.00 | 0.05/43.96/52.35 | 89.40 |
| step2 · Stock | 326.81 | 191.30 | 80.90 | 278.11 | 385.30 | 169.35 | 228.00 | 0.06/13.16/13.25 | 75.00 |
| step2 · Split | 319.49 | 197.12 | 75.69 | 280.81 | 335.51 | 174.17 | 228.00 | 0.06/12.96/13.13 | 82.29 |

Each case row shows medians except for the worst observed completion time. The larger JSON contains the sample variances, minima and maxima for every reported case.

## daily

4 blocks · auto memory · 4096 token cap · [processes](daily.csv) · [all metrics](daily.json)

| Arm | Runs | Decode median | Min–max | Variance | Effective median | Text median | Sweep s median | Worst s | First ms¹ | Payload p50/95/99 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock | 4 | 171.61 | 152.54–184.98 | 283.78 | 166.03 | 92.37 | 35.84 | 39.31 | 247.95 | 0.08/15.39/19.96 |
| Split | 4 | 181.73 | 179.37–186.51 | 9.27 | 174.85 | 99.67 | 31.68 | 32.80 | 243.11 | 7.91/13.08/14.79 |

¹ Median of the per-process mean first-event latency. The three gap figures are medians of the corresponding per-process percentiles.

| Arm | Generated | New prompt | Reused | Prompt t/s | Hit %² | Draft % | RAM MiB | VRAM MiB | Host read MiB³ | Hard faults³ | GPU % | PCIe RX GiB³ | TX GiB³ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock | 22582 | 1876 | 912 | 437.9 | 85.74 | 71.84 | 16,547 | 9,513 | 371 | 0 | 97.4 | 86.7 | 13.5 |
| Split | 22265 | 1912 | 876 | 439.5 | 85.22 | 71.49 | 16,491 | 9,404 | 359 | 4 | 96.8 | 80.3 | 12.7 |

² Mean logged request hit rate. The engine counts additional directly fetched experts separately. ³ Median per process. Generated, new and reused counts are pooled totals. Prompt throughput divides newly processed tokens by prefill time, and draft rate pools accepted and offered drafts.

| Arm vs first | Paired decode % | Effective % | Wall % | P99 % | Matches incl. reasoning | Same cache slots |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Split | 7.99 [-1.55, 17.53] | 7.64 [-1.52, 16.81] | -7.08 [-18.08, 3.92] | -21.96 [-34.76, -9.17] | 3/20 | 0/20 |

As a sensitivity check, two-sided sign-flip probabilities on paired log ratios are decode 0.5000, effective 0.5000, wall_s 0.3750. The small samples, reversed order within neighboring pairs and large storage swings limit inference. These are exploratory checks without a multiple-testing adjustment.

| Case and arm | Prompt read t/s | Decode t/s | Effective t/s | Wall ms | Worst ms | First ms | Reused | P50/95/99 ms | Draft % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| daily-code · Stock | 254.03 | 172.15 | 168.57 | 10,953.46 | 11,817.57 | 234.53 | 0.00 | 0.04/16.72/25.13 | 80.12 |
| daily-code · Split | 273.66 | 198.45 | 194.20 | 8,774.07 | 10,145.69 | 219.83 | 0.00 | 0.04/13.50/15.21 | 79.61 |
| daily-reason · Stock | 417.53 | 186.43 | 180.19 | 10,415.11 | 14,859.27 | 248.11 | 0.00 | 0.04/15.37/18.99 | 80.87 |
| daily-reason · Split | 385.66 | 201.57 | 195.12 | 9,353.57 | 10,399.77 | 265.04 | 0.00 | 0.04/12.69/13.76 | 80.82 |
| daily-lt · Stock | 382.09 | 159.53 | 157.06 | 12,954.27 | 13,895.70 | 213.94 | 0.00 | 8.38/12.49/15.85 | 58.93 |
| daily-lt · Split | 413.42 | 158.68 | 156.16 | 13,762.69 | 14,173.63 | 205.36 | 0.00 | 8.97/12.78/14.32 | 58.13 |
| tool · Stock | 777.78 | 174.17 | 72.37 | 456.09 | 601.30 | 330.34 | 0.00 | 0.06/49.76/58.17 | 85.43 |
| tool · Split | 771.67 | 165.85 | 73.36 | 472.56 | 514.41 | 325.46 | 0.00 | 0.05/54.82/62.77 | 95.45 |
| step2 · Stock | 298.64 | 179.40 | 68.55 | 290.10 | 300.86 | 186.55 | 228.00 | 0.05/14.46/14.88 | 80.62 |
| step2 · Split | 300.32 | 174.40 | 71.42 | 321.09 | 371.44 | 200.22 | 228.00 | 0.06/14.41/15.44 | 73.61 |

Each case row shows medians except for the worst observed completion time. The larger JSON contains the sample variances, minima and maxima for every reported case.

## steadyfull

6 blocks · full memory · 800 token cap · [processes](steadyfull.csv) · [all metrics](steadyfull.json)

| Arm | Runs | Decode median | Min–max | Variance | Effective median | Text median | Sweep s median | Worst s | First ms¹ | Payload p50/95/99 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock | 6 | 182.30 | 130.84–198.20 | 735.57 | 172.63 | 2.12 | 18.54 | 25.78 | 245.03 | 0.05/14.58/17.42 |
| Split | 6 | 194.15 | 181.71–197.15 | 34.33 | 184.00 | 0.00 | 17.39 | 18.72 | 236.15 | 0.04/12.85/14.70 |

¹ Median of the per-process mean first-event latency. The three gap figures are medians of the corresponding per-process percentiles.

| Arm | Generated | New prompt | Reused | Prompt t/s | Hit %² | Draft % | RAM MiB | VRAM MiB | Host read MiB³ | Hard faults³ | GPU % | PCIe RX GiB³ | TX GiB³ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock | 19200 | 1566 | 0 | 277.2 | 91.33 | 76.64 | 16,481 | 9,973 | 199 | 0 | 96.9 | 50.1 | 8.2 |
| Split | 19200 | 1566 | 0 | 288.9 | 91.27 | 76.71 | 16,427 | 9,941 | 198 | 0 | 96.6 | 50.4 | 7.5 |

² Mean logged request hit rate. The engine counts additional directly fetched experts separately. ³ Median per process. Generated, new and reused counts are pooled totals. Prompt throughput divides newly processed tokens by prefill time, and draft rate pools accepted and offered drafts.

| Arm vs first | Paired decode % | Effective % | Wall % | P99 % | Matches incl. reasoning | Same cache slots |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Split | 14.42 [-0.25, 32.05] | 13.94 [-0.59, 31.68] | -9.71 [-21.75, 0.78] | -22.01 [-53.05, 5.79] | 4/24 | 24/24 |

As a sensitivity check, two-sided sign-flip probabilities on paired log ratios are decode 0.2500, effective 0.2500, wall_s 0.2500. The small samples, reversed order within neighboring pairs and large storage swings limit inference. These are exploratory checks without a multiple-testing adjustment.

| Case and arm | Prompt read t/s | Decode t/s | Effective t/s | Wall ms | Worst ms | First ms | Reused | P50/95/99 ms | Draft % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| gen-code · Stock | 276.76 | 170.24 | 161.87 | 4,943.83 | 7,614.29 | 225.92 | 0.00 | 7.72/14.92/17.69 | 74.72 |
| gen-code · Split | 288.61 | 185.94 | 177.62 | 4,504.05 | 4,758.36 | 213.20 | 0.00 | 7.78/12.62/14.26 | 74.72 |
| gen-reason · Stock | 358.98 | 215.13 | 201.09 | 3,978.78 | 5,439.64 | 278.54 | 0.00 | 0.04/13.81/16.20 | 85.79 |
| gen-reason · Split | 373.26 | 226.83 | 211.82 | 3,778.09 | 4,130.01 | 255.73 | 0.00 | 0.03/12.86/14.62 | 87.81 |
| gen-lt · Stock | 266.67 | 166.97 | 157.99 | 5,067.31 | 7,777.59 | 275.72 | 0.00 | 7.91/13.95/16.54 | 67.42 |
| gen-lt · Split | 271.65 | 176.37 | 166.97 | 4,791.24 | 5,718.32 | 263.20 | 0.00 | 8.10/13.06/15.04 | 67.61 |
| gen-short · Stock | 262.30 | 177.25 | 169.82 | 4,723.87 | 5,594.13 | 204.93 | 0.00 | 0.05/15.14/17.26 | 76.95 |
| gen-short · Split | 266.29 | 196.75 | 187.72 | 4,261.60 | 4,523.44 | 207.51 | 0.00 | 0.04/12.94/14.26 | 76.30 |

Each case row shows medians except for the worst observed completion time. The larger JSON contains the sample variances, minima and maxima for every reported case.

## matrixp

6 blocks · partial memory · 1536 token cap · [processes](matrixp.csv) · [all metrics](matrixp.json)

| Arm | Runs | Decode median | Min–max | Variance | Effective median | Text median | Sweep s median | Worst s | First ms¹ | Payload p50/95/99 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock | 6 | 145.32 | 112.22–167.03 | 408.71 | 13.15 | 1.42 | 68.67 | 75.70 | 6,911.00 | 0.04/22.16/41.33 |
| Split | 6 | 169.15 | 162.27–178.09 | 27.65 | 15.31 | 1.47 | 68.23 | 69.70 | 6,857.88 | 0.04/18.72/28.48 |

¹ Median of the per-process mean first-event latency. The three gap figures are medians of the corresponding per-process percentiles.

| Arm | Generated | New prompt | Reused | Prompt t/s | Hit %² | Draft % | RAM MiB | VRAM MiB | Host read MiB³ | Hard faults³ | GPU % | PCIe RX GiB³ | TX GiB³ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock | 5787 | 1482390 | 197952 | 3,936.8 | 86.01 | 78.69 | 15,162 | 9,896 | 461 | 74,396 | 94.2 | 599.5 | 88.4 |
| Split | 6676 | 1482390 | 197952 | 4,022.5 | 85.72 | 83.35 | 15,288 | 9,784 | 459 | 78,942 | 95.0 | 596.7 | 92.8 |

² Mean logged request hit rate. The engine counts additional directly fetched experts separately. ³ Median per process. Generated, new and reused counts are pooled totals. Prompt throughput divides newly processed tokens by prefill time, and draft rate pools accepted and offered drafts.

| Arm vs first | Paired decode % | Effective % | Wall % | P99 % | Matches incl. reasoning | Same cache slots |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Split | 18.85 [6.47, 33.32] | 20.00 [-3.90, 43.77] | -1.93 [-6.64, 1.95] | -22.04 [-48.14, 4.52] | 19/54 | 54/54 |

As a sensitivity check, two-sided sign-flip probabilities on paired log ratios are decode 0.0938, effective 0.2812, wall_s 0.5625. The small samples, reversed order within neighboring pairs and large storage swings limit inference. These are exploratory checks without a multiple-testing adjustment.

| Case and arm | Prompt read t/s | Decode t/s | Effective t/s | Wall ms | Worst ms | First ms | Reused | P50/95/99 ms | Draft % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| json · Stock | 1,285.89 | 126.82 | 63.63 | 1,708.78 | 1,983.02 | 820.02 | 0.00 | 0.05/27.66/46.62 | 79.85 |
| json · Split | 1,383.03 | 130.63 | 63.46 | 1,646.50 | 1,928.38 | 767.33 | 0.00 | 0.04/27.55/38.68 | 78.46 |
| code · Stock | 3,498.68 | 129.86 | 34.48 | 3,350.11 | 3,936.12 | 2,372.55 | 0.00 | 0.06/23.16/43.37 | 80.93 |
| code · Split | 3,480.71 | 148.82 | 35.68 | 3,262.58 | 3,749.95 | 2,387.83 | 0.00 | 0.06/20.24/37.84 | 83.31 |
| reason · Stock | 4,099.26 | 153.97 | 50.58 | 5,954.87 | 7,690.81 | 4,025.39 | 0.00 | 0.04/20.71/36.22 | 86.71 |
| reason · Split | 4,105.29 | 187.80 | 54.11 | 5,665.80 | 8,785.51 | 4,027.96 | 0.00 | 0.04/16.10/21.83 | 90.31 |
| extract · Stock | 4,208.31 | 152.86 | 4.88 | 8,348.25 | 11,736.45 | 7,824.19 | 0.00 | 0.15/17.53/18.31 | 75.92 |
| extract · Split | 4,170.65 | 166.63 | 12.77 | 8,576.59 | 8,886.78 | 7,890.93 | 0.00 | 0.04/16.45/17.99 | 85.06 |
| turn · Stock | 239.25 | 113.39 | 54.51 | 294.86 | 372.42 | 166.97 | 32,764.00 | 13.26/20.03/21.36 | 58.33 |
| turn · Split | 250.90 | 135.02 | 56.52 | 283.11 | 297.78 | 171.59 | 32,764.00 | 12.69/19.50/20.19 | 66.67 |
| report · Stock | 4,252.36 | 177.11 | 2.77 | 15,687.67 | 16,582.91 | 15,463.45 | 0.00 | 0.04/16.85/20.61 | 80.33 |
| report · Split | 4,276.97 | 190.89 | 2.82 | 15,594.22 | 15,987.30 | 15,377.87 | 0.00 | 0.04/14.92/15.81 | 84.38 |
| long · Stock | 4,022.08 | 167.71 | 6.70 | 32,318.63 | 34,823.68 | 30,628.28 | 0.00 | 0.04/14.86/17.59 | 74.72 |
| long · Split | 4,053.71 | 170.29 | 5.50 | 31,739.05 | 32,338.40 | 30,391.96 | 0.00 | 0.04/14.67/16.05 | 74.84 |
| tool · Stock | 700.99 | 159.08 | 62.86 | 525.32 | 559.82 | 370.44 | 0.00 | 0.05/58.31/66.71 | 95.45 |
| tool · Split | 628.21 | 161.78 | 61.97 | 532.51 | 551.95 | 389.29 | 0.00 | 0.05/57.07/66.63 | 95.45 |
| step2 · Stock | 310.57 | 126.88 | 62.51 | 347.77 | 373.88 | 190.52 | 228.00 | 0.07/22.35/22.99 | 77.50 |
| step2 · Split | 299.41 | 126.29 | 53.56 | 317.10 | 348.96 | 190.80 | 228.00 | 0.06/22.07/22.51 | 77.50 |

Each case row shows medians except for the worst observed completion time. The larger JSON contains the sample variances, minima and maxima for every reported case.

## storage

2 blocks · full memory · 640 token cap · [processes](storage.csv) · [all metrics](storage.json)

| Arm | Runs | Decode median | Min–max | Variance | Effective median | Text median | Sweep s median | Worst s | First ms¹ | Payload p50/95/99 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock | 2 | 165.49 | 146.90–184.08 | 691.23 | 156.10 | 0.00 | 16.59 | 18.37 | 239.32 | 0.04/16.01/27.30 |
| primary | 2 | 170.44 | 149.48–191.40 | 878.71 | 159.66 | 0.00 | 16.28 | 18.28 | 264.90 | 0.04/16.23/21.34 |
| split | 2 | 196.70 | 194.22–199.18 | 12.28 | 183.19 | 0.00 | 13.98 | 14.24 | 249.21 | 0.04/12.84/15.13 |
| split+moe | 2 | 193.37 | 191.43–195.32 | 7.55 | 180.74 | 0.00 | 14.17 | 14.30 | 239.52 | 0.04/12.94/14.91 |
| vendor+awake | 2 | 162.76 | 160.93–164.59 | 6.71 | 152.66 | 0.00 | 16.77 | 16.83 | 267.56 | 0.04/15.31/30.80 |

¹ Median of the per-process mean first-event latency. The three gap figures are medians of the corresponding per-process percentiles.

| Arm | Generated | New prompt | Reused | Prompt t/s | Hit %² | Draft % | RAM MiB | VRAM MiB | Host read MiB³ | Hard faults³ | GPU % | PCIe RX GiB³ | TX GiB³ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock | 5120 | 522 | 0 | 295.1 | 91.09 | 75.11 | 16,481 | 9,865 | 159 | 0 | 97.5 | 36.3 | 6.0 |
| primary | 5120 | 522 | 0 | 261.3 | 90.85 | 77.42 | 16,406 | 9,742 | 159 | 1 | 96.8 | 36.3 | 6.1 |
| split | 5120 | 522 | 0 | 287.0 | 91.06 | 77.32 | 16,427 | 9,718 | 158 | 0 | 97.6 | 36.1 | 6.0 |
| split+moe | 5120 | 522 | 0 | 297.4 | 91.19 | 75.94 | 16,425 | 9,935 | 160 | 0 | 97.2 | 36.5 | 6.0 |
| vendor+awake | 5120 | 522 | 0 | 261.0 | 91.06 | 75.17 | 16,481 | 9,829 | 159 | 0 | 97.5 | 39.1 | 6.3 |

² Mean logged request hit rate. The engine counts additional directly fetched experts separately. ³ Median per process. Generated, new and reused counts are pooled totals. Prompt throughput divides newly processed tokens by prefill time, and draft rate pools accepted and offered drafts.

## screen

2 blocks · partial memory · 448 token cap · [processes](screen.csv) · [all metrics](screen.json)

| Arm | Runs | Decode median | Min–max | Variance | Effective median | Text median | Sweep s median | Worst s | First ms¹ | Payload p50/95/99 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| vendor+E | 2 | 174.44 | 171.45–177.43 | 17.85 | 158.68 | 0.00 | 11.30 | 11.49 | 264.97 | 0.04/15.52/24.01 |
| base+E | 2 | 164.28 | 161.69–166.87 | 13.41 | 149.65 | 0.00 | 11.98 | 12.14 | 276.13 | 0.05/16.35/24.42 |
| worker+E | 2 | 162.98 | 157.70–168.26 | 55.74 | 149.03 | 0.00 | 12.04 | 12.44 | 267.18 | 0.06/16.54/26.91 |
| rotate+E | 2 | 171.43 | 164.19–178.66 | 104.71 | 155.22 | 0.00 | 11.56 | 12.02 | 282.26 | 0.05/16.16/23.52 |
| cvec+E | 2 | 174.91 | 169.50–180.32 | 58.47 | 159.08 | 0.00 | 11.28 | 11.64 | 264.94 | 0.04/15.01/23.37 |
| moe+E | 2 | 183.15 | 182.04–184.27 | 2.48 | 166.25 | 0.00 | 10.78 | 10.84 | 257.92 | 0.04/14.38/22.31 |
| plan+E | 2 | 176.44 | 172.74–180.14 | 27.36 | 161.19 | 0.00 | 11.12 | 11.35 | 249.41 | 0.04/14.76/23.00 |
| smt+E | 2 | 182.11 | 181.65–182.56 | 0.41 | 165.76 | 0.00 | 10.81 | 10.83 | 251.54 | 0.04/14.37/22.93 |
| submit+E | 2 | 169.76 | 157.91–181.60 | 280.46 | 154.70 | 0.00 | 11.64 | 12.44 | 267.23 | 0.05/16.24/26.08 |
| all+E | 2 | 181.20 | 179.24–183.16 | 7.68 | 164.44 | 0.00 | 10.90 | 10.97 | 261.15 | 0.05/14.62/20.95 |

¹ Median of the per-process mean first-event latency. The three gap figures are medians of the corresponding per-process percentiles.

| Arm | Generated | New prompt | Reused | Prompt t/s | Hit %² | Draft % | RAM MiB | VRAM MiB | Host read MiB³ | Hard faults³ | GPU % | PCIe RX GiB³ | TX GiB³ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| vendor+E | 3584 | 522 | 0 | 270.0 | 90.04 | 74.73 | 9,563 | 9,682 | 118 | 8 | 90.0 | 47.2 | 27.2 |
| base+E | 3584 | 522 | 0 | 257.9 | 90.12 | 73.41 | 9,497 | 10,045 | 122 | 42 | 91.1 | 43.5 | 24.3 |
| worker+E | 3584 | 522 | 0 | 260.1 | 89.96 | 73.30 | 9,497 | 9,999 | 122 | 0 | 89.6 | 49.8 | 33.3 |
| rotate+E | 3584 | 522 | 0 | 254.6 | 89.71 | 74.68 | 9,753 | 9,855 | 118 | 0 | 95.5 | 48.9 | 27.9 |
| cvec+E | 3584 | 522 | 0 | 265.0 | 90.11 | 73.09 | 9,622 | 9,725 | 123 | 0 | 90.0 | 52.1 | 29.8 |
| moe+E | 3584 | 522 | 0 | 268.9 | 90.14 | 74.29 | 9,558 | 9,813 | 122 | 0 | 91.7 | 56.3 | 34.1 |
| plan+E | 3584 | 522 | 0 | 279.1 | 89.92 | 73.15 | 9,557 | 9,701 | 119 | 0 | 92.0 | 47.6 | 32.2 |
| smt+E | 3584 | 522 | 0 | 281.4 | 90.45 | 74.13 | 9,558 | 9,813 | 120 | 0 | 92.0 | 53.7 | 34.9 |
| submit+E | 3584 | 522 | 0 | 259.2 | 89.80 | 74.09 | 9,560 | 9,748 | 120 | 2 | 91.5 | 47.8 | 33.2 |
| all+E | 3584 | 522 | 0 | 271.3 | 89.90 | 73.22 | 9,750 | 10,056 | 121 | 0 | 96.1 | 52.1 | 31.4 |

² Mean logged request hit rate. The engine counts additional directly fetched experts separately. ³ Median per process. Generated, new and reused counts are pooled totals. Prompt throughput divides newly processed tokens by prefill time, and draft rate pools accepted and offered drafts.

## exactp

1 blocks · partial memory · 384 token cap · [processes](exactp.csv) · [all metrics](exactp.json)

| Arm | Runs | Decode median | Min–max | Variance | Effective median | Text median | Sweep s median | Worst s | First ms¹ | Payload p50/95/99 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| vendor+routes+exact | 1 | 92.22 | 92.22–92.22 | 0.00 | 37.84 | 2.56 | 31.66 | 31.66 | 3,132.97 | 0.05/29.35/103.55 |
| release+split+routes+exact | 1 | 126.95 | 126.95–126.95 | 0.00 | 66.15 | 4.47 | 18.11 | 18.11 | 1,466.62 | 0.04/21.29/28.23 |

¹ Median of the per-process mean first-event latency. The three gap figures are medians of the corresponding per-process percentiles.

| Arm | Generated | New prompt | Reused | Prompt t/s | Hit %² | Draft % | RAM MiB | VRAM MiB | Host read MiB³ | Hard faults³ | GPU % | PCIe RX GiB³ | TX GiB³ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| vendor+routes+exact | 1198 | 25903 | 228 | 1,394.2 | 41.63 | 82.73 | 11,996 | 10,050 | 217 | 37,675 | 64.1 | 144.3 | 18.8 |
| release+split+routes+exact | 1198 | 25903 | 228 | 3,013.7 | 41.63 | 82.73 | 12,111 | 9,854 | 217 | 37,235 | 89.6 | 154.3 | 19.1 |

² Mean logged request hit rate. The engine counts additional directly fetched experts separately. ³ Median per process. Generated, new and reused counts are pooled totals. Prompt throughput divides newly processed tokens by prefill time, and draft rate pools accepted and offered drafts.

| Arm vs first | Paired decode % | Effective % | Wall % | P99 % | Matches incl. reasoning | Same cache slots |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| release+split+routes+exact | 37.65 | 74.83 | -42.80 | -72.74 | 6/6 | 6/6 |

| Case and arm | Prompt read t/s | Decode t/s | Effective t/s | Wall ms | Worst ms | First ms | Reused | P50/95/99 ms | Draft % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| json · vendor+routes+exact | 457.55 | 85.50 | 35.19 | 3,836.60 | 3,836.60 | 2,267.99 | 0.00 | 0.05/39.19/103.60 | 90.11 |
| json · release+split+routes+exact | 950.79 | 137.33 | 65.21 | 2,070.30 | 2,070.30 | 1,098.52 | 0.00 | 0.04/20.73/25.75 | 90.11 |
| code · vendor+routes+exact | 2,149.00 | 88.16 | 36.52 | 6,544.77 | 6,544.77 | 3,844.78 | 0.00 | 0.05/32.35/108.51 | 87.13 |
| code · release+split+routes+exact | 3,392.13 | 131.90 | 56.19 | 4,253.31 | 4,253.31 | 2,452.87 | 0.00 | 0.04/23.85/30.36 | 87.13 |
| reason · vendor+routes+exact | 1,451.97 | 91.58 | 24.79 | 15,488.95 | 15,488.95 | 11,307.13 | 0.00 | 0.04/29.39/106.10 | 87.31 |
| reason · release+split+routes+exact | 4,159.43 | 131.60 | 55.92 | 6,867.01 | 6,867.01 | 3,959.22 | 0.00 | 0.03/21.11/22.24 | 87.31 |
| gen-code · vendor+routes+exact | 154.47 | 93.86 | 85.85 | 4,472.91 | 4,472.91 | 392.89 | 0.00 | 10.61/26.79/33.07 | 71.80 |
| gen-code · release+split+routes+exact | 128.96 | 116.33 | 102.51 | 3,745.82 | 3,745.82 | 455.97 | 0.00 | 10.68/20.41/21.55 | 71.80 |
| tool · vendor+routes+exact | 303.88 | 141.03 | 37.40 | 882.37 | 882.37 | 719.31 | 0.00 | 0.05/64.92/77.86 | 95.45 |
| tool · release+split+routes+exact | 412.63 | 141.03 | 45.15 | 730.84 | 730.84 | 567.63 | 0.00 | 0.05/65.35/78.48 | 95.45 |
| step2 · vendor+routes+exact | 216.45 | 126.37 | 52.53 | 437.86 | 437.86 | 265.69 | 228.00 | 0.06/20.36/20.53 | 81.25 |
| step2 · release+split+routes+exact | 202.43 | 121.69 | 51.83 | 443.73 | 443.73 | 265.49 | 228.00 | 0.06/21.32/21.34 | 81.25 |

Each case row shows medians except for the worst observed completion time. The larger JSON contains the sample variances, minima and maxima for every reported case.

## normalp

1 blocks · partial memory · 384 token cap · [processes](normalp.csv) · [all metrics](normalp.json)

| Arm | Runs | Decode median | Min–max | Variance | Effective median | Text median | Sweep s median | Worst s | First ms¹ | Payload p50/95/99 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| vendor+routes | 1 | 118.58 | 118.58–118.58 | 0.00 | 97.81 | 2.11 | 13.27 | 13.27 | 409.06 | 0.05/23.83/95.49 |
| release+split+routes | 1 | 163.95 | 163.95–163.95 | 0.00 | 126.53 | 2.61 | 10.72 | 10.72 | 430.58 | 0.04/17.87/26.76 |
| vendor+routes+predict | 1 | 162.95 | 162.95–162.95 | 0.00 | 129.85 | 3.33 | 9.90 | 9.90 | 358.69 | 0.05/17.73/26.64 |

¹ Median of the per-process mean first-event latency. The three gap figures are medians of the corresponding per-process percentiles.

| Arm | Generated | New prompt | Reused | Prompt t/s | Hit %² | Draft % | RAM MiB | VRAM MiB | Host read MiB³ | Hard faults³ | GPU % | PCIe RX GiB³ | TX GiB³ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| vendor+routes | 1298 | 1484 | 228 | 654.9 | 83.37 | 72.74 | 9,806 | 9,614 | 124 | 808 | 90.2 | 46.4 | 25.9 |
| release+split+routes | 1356 | 1484 | 228 | 628.0 | 84.33 | 75.03 | 9,831 | 9,590 | 126 | 842 | 82.7 | 45.4 | 25.3 |
| vendor+routes+predict | 1285 | 1484 | 228 | 766.5 | 83.08 | 76.26 | 9,844 | 9,569 | 120 | 764 | 88.2 | 48.8 | 28.6 |

² Mean logged request hit rate. The engine counts additional directly fetched experts separately. ³ Median per process. Generated, new and reused counts are pooled totals. Prompt throughput divides newly processed tokens by prefill time, and draft rate pools accepted and offered drafts.

| Arm vs first | Paired decode % | Effective % | Wall % | P99 % | Matches incl. reasoning | Same cache slots |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| release+split+routes | 38.26 | 29.37 | -19.25 | -71.98 | 1/6 | 6/6 |
| vendor+routes+predict | 37.41 | 32.76 | -25.43 | -72.11 | 1/6 | 6/6 |

| Case and arm | Prompt read t/s | Decode t/s | Effective t/s | Wall ms | Worst ms | First ms | Reused | P50/95/99 ms | Draft % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| json · vendor+routes | 1,002.94 | 88.24 | 44.02 | 2,044.66 | 2,044.66 | 1,032.36 | 0.00 | 0.06/40.13/67.06 | 63.53 |
| json · release+split+routes | 926.70 | 146.65 | 69.52 | 2,143.26 | 2,143.26 | 1,136.60 | 0.00 | 0.03/26.90/45.95 | 80.99 |
| json · vendor+routes+predict | 1,422.22 | 126.96 | 59.53 | 1,360.65 | 1,360.65 | 731.79 | 0.00 | 0.05/27.55/36.89 | 83.33 |
| gen-code · vendor+routes | 226.19 | 103.64 | 96.66 | 3,972.58 | 3,972.58 | 277.34 | 0.00 | 8.02/25.32/106.10 | 69.23 |
| gen-code · release+split+routes | 245.69 | 167.03 | 150.92 | 2,544.36 | 2,544.36 | 254.11 | 0.00 | 0.06/15.55/22.73 | 72.01 |
| gen-code · vendor+routes+predict | 259.09 | 162.09 | 147.43 | 2,604.56 | 2,604.56 | 244.03 | 0.00 | 8.24/15.03/20.35 | 72.55 |
| gen-reason · vendor+routes | 408.07 | 149.24 | 137.21 | 2,798.62 | 2,798.62 | 235.28 | 0.00 | 0.04/18.51/31.80 | 80.77 |
| gen-reason · release+split+routes | 473.96 | 206.56 | 186.06 | 2,063.80 | 2,063.80 | 213.37 | 0.00 | 0.03/14.54/20.12 | 86.22 |
| gen-reason · vendor+routes+predict | 359.68 | 194.73 | 170.69 | 2,249.68 | 2,249.68 | 286.48 | 0.00 | 0.04/15.90/23.64 | 84.48 |
| gen-lt · vendor+routes | 217.82 | 124.19 | 112.91 | 3,401.01 | 3,401.01 | 318.90 | 0.00 | 8.27/18.96/27.22 | 68.66 |
| gen-lt · release+split+routes | 241.76 | 147.47 | 132.74 | 2,892.79 | 2,892.79 | 297.85 | 0.00 | 9.21/15.60/24.84 | 63.16 |
| gen-lt · vendor+routes+predict | 242.65 | 153.60 | 137.84 | 2,785.91 | 2,785.91 | 294.25 | 0.00 | 0.06/17.74/25.32 | 68.84 |
| tool · vendor+routes | 739.62 | 91.41 | 51.40 | 642.07 | 642.07 | 365.35 | 0.00 | 0.05/120.34/136.27 | 100.00 |
| tool · release+split+routes | 511.75 | 113.79 | 48.79 | 676.37 | 676.37 | 476.48 | 0.00 | 0.06/80.88/98.83 | 72.41 |
| tool · vendor+routes+predict | 739.62 | 139.24 | 63.93 | 516.19 | 516.19 | 360.23 | 0.00 | 0.05/59.23/68.01 | 100.00 |
| step2 · vendor+routes | 247.52 | 117.95 | 55.81 | 412.11 | 412.11 | 225.14 | 228.00 | 0.07/22.77/23.95 | 72.22 |
| step2 · release+split+routes | 280.90 | 108.37 | 55.56 | 395.99 | 395.99 | 205.08 | 228.00 | 0.06/24.27/25.07 | 85.71 |
| step2 · vendor+routes+predict | 242.72 | 111.76 | 50.14 | 378.97 | 378.97 | 235.35 | 228.00 | 0.05/23.53/23.55 | 62.50 |

Each case row shows medians except for the worst observed completion time. The larger JSON contains the sample variances, minima and maxima for every reported case.
