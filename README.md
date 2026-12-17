# Strata inference optimization on an RTX 3080

A systems performance case study by [extasyys](https://github.com/extasyys). I profiled 35B MoE inference on Windows, built a split-storage reader for the embedding table, and measured both generated-token throughput and request completion time. [Strata](https://github.com/Niko1221/Strata) is the upstream inference engine. The [homelab project](https://github.com/extasyys/homelab-security-lab) documents the isolated agent VM and how it connected to the inference workstation.

## Peak and sustained throughput

| What the run measured | Generated tokens/s | Scope |
|---|---:|---|
| Highest measured decode rate | **234.26** | Experimental split reader with fused MoE combine. Capped at 640 tokens before a final answer. |
| Released split reader peak | **232.49** | A reasoning request capped at 800 tokens before a final answer. |
| Fastest completed answer with the split reader | **221.18** | One 637-token reasoning response during the 100-request session. |
| 20 completed coding requests | **206.83 decode / 203.33 across requests** | All 20 reached 200 during decode. 17 reached 200 across request time. |
| Complete 100-request session | **181.43 overall** | 151,376 generated tokens in 834.36 seconds, including prefill and time between requests. |

[Throughput breakdown and per-request evidence](PERFORMANCE.md)

## Results

The matched comparison used six shuffled pairs of fresh processes, with five scored requests per process and the same model, request parameters, expert memory budget, and effective cache size.

| Metric | Vendor engine | Split reader |
|---|---:|---:|
| Generated tokens/s during decode | 160.84 | **177.45** |
| Generated tokens/s including prefill and streaming | 155.87 | **172.14** |
| Final-text tokens/s over request time | 78.15 | **79.99** |
| Total time for 30 requests | 242.84 s | 243.04 s |
| Mean preparation time per verification window | 1.113 ms | **0.066 ms** |
| Largest observed gap between stream payloads | 153.04 ms | **87.10 ms** |

Decode throughput improved **10.3%** in the matched suite. The split build produced more reasoning and output tokens, and total request time stayed effectively flat. In a separate automatic-cache experiment, one split-reader gap reached 796.52 ms. The mixed workload stayed below the 200 tokens/s target.

## How it works

ETW/WPR, CUDA activity tracing with CUPTI, and engine timers identified intermittent waits for small reads from the per-layer embedding (PLE) table. A separate trace also captured a 4.7 ms CPU scheduling delay. The [three-file patch](release.patch) routes reads of up to 16 PLE rows to a byte-identical SATA SSD replica and leaves bulk reads on NVMe. Both handles use the same Windows I/O completion port. The reader validates replica pages with CRC32C. A failed read or checksum disables the replica and retries on the primary file. The patch preserves model files, expert routing, numerical kernels, and draft verification.

**Test system:** Ryzen 7 9800X3D, RTX 3080 10 GB (SM 8.6), 32 GB DDR5, Windows 11. The workload used Qwen4-35B-A3B GSQ-RCO IQ3_XXS, a 131,072-token context window, and INT8 KV cache. The matched tests used the same user-applied GPU tuning for both engines. Results describe this setup.

## Inspect and reproduce

- [Results and limitations](RESULTS.md) · [Benchmark tables](evidence/TABLES.md) · [Interactive comparison](evidence/compare.html)
- [Engineering journal](JOURNAL.md) · [Benchmark and build procedures](REPRODUCE.md)
- [Verify the headline numbers and run the Windows I/O tests](VERIFY.md) using the published data and synthetic files
- [Source patch](release.patch) · [Original I/O test results](evidence/release-io.txt) · [Deterministic and numerical checks](RESULTS.md#quality-and-stability)

The release patch targets [upstream commit `84b1e8307f54`](https://github.com/Niko1221/Strata/tree/84b1e8307f5447a2f4a86113b9dedf1556db9506), packaged as Strata 0.1.77. This repository publishes source patches, tooling, and benchmark summaries. Model weights, compiled engines, local deployment configuration, and raw traces are kept private. The historical launch scripts depend on the exact benchmark setup. See [upstream licensing and bundled component notices](LICENSE-Strata.txt).
