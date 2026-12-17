# Strata on the RTX 3080 10 GB

**13 December 2026 · Single stream · 131,072 context · Qwen4 35B A3B GSQ-RCO IQ3_XXS · INT8 KV**

The split reader reduced the worst preparation stalls and made generation more consistent. **Sustained 200 tokens/s was not reached.** In the matched everyday test, both engines spent about four minutes on 30 requests each. The new build generated 10.5% more tokens in that time. The median time to finish five requests actually increased by 1.83 seconds. For that reason the original remains the default. The separate build is available for workloads where steadier streaming matters.

[Interactive comparison](evidence/compare.html) · [Use or roll back the build](README.md) · [Benchmark tables](evidence/TABLES.md) · [Reproduce the measurements](REPRODUCE.md) · [Journal](JOURNAL.md) · [Source patch](release.patch)

## Sustained performance through the local Hermes gate

The opt-in build ran **100 consecutive requests** in one process. It generated 151,376 tokens across 20 five-task cycles. All finished naturally. Total elapsed time was 834.36 seconds including client-side monitoring between requests. The server used the existing automatic cache policy with 3,646 GPU slots and 9.63 GiB of resident experts. The test requested up to 8,192 output tokens per answer. This was an endurance test on the local build alone. The following rates include reasoning.

| Task | Requests | Pooled decode tokens/s | Tokens/s including prompt | Requests reaching 200 during decode |
| --- | ---: | ---: | ---: | ---: |
| Coding | 20 | 206.83 | 203.33 | 20 |
| Arithmetic with explanation | 20 | 213.54 | 198.84 | 20 |
| Lithuanian explanations | 20 | 176.12 | 174.63 | 0 |
| Synthetic tool calls | 20 | 146.45 | 68.87 | 0 |
| Tool-result replies | 20 | 142.25 | 62.61 | 0 |
| **All** | **100** | **189.04** | **184.00** | **40** |

Across the entire session including sampling and time between requests, throughput was 181.43 tokens/s. Five-request cycles ranged from 184.96 to 194.08 during decode and 180.24 to 186.86 including prompt time. This mix contains 81,118 tokens of Lithuanian output and reasoning. A different mix can have a different average.

* All 20 function names and order IDs matched. Only 4/20 follow-ups were strict JSON, although all 20 matched the expected result after stripping formatting. Arithmetic, coding and language checks were limited to expected numbers, a function definition and nonempty text. The suite cannot certify general reasoning or coding quality.
* The maximum observed gap between stream payloads was 95.13 ms across 146,644 intervals. There were no restarts or token-count discrepancies. Including startup the reader completed 1,117,832 secondary and 12,804 primary reads without a retry. The longer gap from the separate paired test remains in the results below.
* Across all 200 request-boundary samples, engine RAM use ranged from 10,838 to 11,084 MiB and device-wide VRAM from 9,623 to 9,631 MiB. The one-second observer started after the first cycle. Before the final request completed, 248 of 759 samples had a power-limit flag and three had a thermal flag. The median GPU temperature was 73°C, peaking at 75°C. All 759 samples showed 9,361 MHz memory. Three later samples around shutdown remain in the file.

[Session summary by cycle and workload](evidence/managed100-summary.json) · [Request records](evidence/managed100.json) · [Device observations](evidence/managed100-watch.json)

## Controlled comparison with the original

The most controlled everyday test ran two engines in paired, shuffled order with six fresh processes per engine. Each process had an unscored warmup and five streamed tasks. The test fixed expert memory at 7.70 GiB, cache slots at 3,773 effective, and PCIe fraction at 0.30. Both arms used the same requests, seed 42, temperature zero, high reasoning effort and a 4,096-token ceiling. These memory constraints apply only to this experiment. The installed profiles keep automatic selection.

| Across all six blocks | Original | Local split reader |
| --- | ---: | ---: |
| Completed requests | 30/30 | 30/30 |
| Generated tokens, including reasoning | 37,851 | 41,837 |
| Generated tokens per second of decode | 160.84 | **177.45** |
| Generated tokens per second of request time | 155.87 | **172.14** |
| Retokenized final text per second of request time | 78.15 | **79.99** |
| Total request time, seconds | 242.84 | 243.04 |
| Median five-request time, seconds | 39.21 | 41.04 |
| Worst five-request time, seconds | 45.96 | 44.41 |
| Slowest to fastest process, decode tokens/s | 135.53–177.75 | 172.94–180.68 |
| Process decode variance, (tokens/s)² | 285.01 | 11.59 |
| Median process p99 stream gap, ms | 21.71 | 20.28 |
| Largest single measured stream gap, ms | 153.04 | 87.10 |
| Requests at 200 generated tokens/s or higher | 0 | 0 |

Rates in the first part of this table are totals divided by total time. The [full tables](evidence/TABLES.md) also give process medians, first-event latency, per-workload p50/p95/p99, prompt reuse, resource samples, faults, traffic and memory peaks. Request time spans the client POST through stream completion, excluding model loading. Stream events can contain bursts or fragments. They approximate delivery pacing. The final-text measure excludes reasoning and tool arguments. All figures use one local request at a time and exclude external network and tool execution.

The split build improved generated throughput in all six paired blocks. The mean paired change was +10.39% for decode and +10.48% including prompt time. Descriptive 95% block bootstrap intervals were +2.93 to +19.06% and +3.22 to +18.80%. Two-sided paired sign-flip p-values were 0.03125 for each. Wall time changed by +1.18% on average with a −9.98 to +11.66% interval and p = 1. These small, order-balanced experiments use repeated prompts, correlated storage behavior and multiple comparisons. They cannot establish general speed or answer-quality guarantees. [Process rows](evidence/dailyfixedp.csv) · [Pooled results](evidence/dailyfixedp-sustain.json) · [All comparisons](evidence/dailyfixedp.json)

The [log audit](evidence/audit.json) covers all nine recorded suites. The 87 processes served 446 scored requests, including 181 length-capped diagnostics and short screening prompts. The hash of each request matched across processes in its suite. The logged engine argument text in both automatic tests matched the separate managed launcher. All fixed-budget blocks used matching slot counts and RAM modes. The individual experiments measure different things and should stay separate.

### Other comparisons

| Workload | Median original → local decode, tokens/s | Median original → local request sweep, s | Scope |
| --- | ---: | ---: | --- |
| Everyday, automatic sizing | 171.61 → 181.73 | 35.84 → 31.68 | Four pairs. Cache sizes differed. GPU settings may have changed. |
| Everyday, matched budget | 165.53 → 178.02 | 39.21 → 41.04 | Six pairs on the user's new GPU profile. |
| Automatic, current GPU curve and 8,192-token request limit | 179.57 → 194.16 | 44.43 → 48.44 | Four pairs. Every answer finished. Cache sizes differed. |
| Full expert arena, four 800-token outputs | 182.30 → 194.15 | 18.54 → 17.39 | Six pairs. All outputs reached the cap. GPU settings uncertain early in the run. |
| 1K through 120K plus three follow-ups | 145.32 → 169.15 | 68.67 → 68.23 | Six matched pairs across two Windows sessions. |

The full-arena test reached 232.49 tokens/s on one reasoning request. Its highest full four-request rate was 197.15. Most tokens were internal reasoning, and none of these capped requests completed an answer. A Windows restart interrupted the length matrix during block 04 after six scored requests. The partial run and two full-arena mode mismatches are logged separately. All completed blocks are included. [Automatic runs](evidence/daily-sustain.json) · [Capped runs](evidence/steadyfull-sustain.json) · [Long-context runs](evidence/matrixp-sustain.json)

For the 108 length-matrix requests, pooled generated throughput including prompt time was 13.83 → 16.31 tokens/s. This low number reflects the tasks, which ask for short answers to large inputs. At 122,880 input tokens the median time to first stream payload was 30.63 → 30.39 seconds and median request duration was 32.32 → 31.74 seconds. Reading a fresh long prompt dominates these short retrieval requests.

### Automatic sizing on the current GPU curve

This follow-up used five requests per process and the existing automatic cache policy. The 8,192-token request limit let the Lithuanian question from the first stability test finish on both engines. The original request body was verified by hash with its original limit before the larger test limit was applied. Each repeat began in a fresh process with a different preceding conversation from the initial soak.

| Pair and start order | Original startup, s | Local startup, s | Original slots / RAM | Local slots / RAM | Decode tokens/s, original → local | Five requests, seconds |
| --- | ---: | ---: | --- | --- | ---: | ---: |
| 1 · original first | 12.0 | 32.4 | 3,451 full | 3,646 partial | 159.62 → 192.06 | 45.58 → 47.27 |
| 2 · local first | 10.6 | 9.7 | 3,636 full | 3,646 full | 201.00 → 197.07 | 38.10 → 48.29 |
| 3 · original first | 10.7 | 9.6 | 3,636 full | 3,646 full | 199.52 → 194.21 | 43.27 → 48.59 |
| 4 · local first | 10.7 | 9.7 | 3,636 full | 3,646 full | 155.22 → 194.11 | 63.15 → 50.84 |

The first local launch saw 18.20 GiB available for an 18.28 GiB threshold. Strata waited 20 seconds before selecting 9.83 GiB of resident experts. Subsequent launches fit the full expert arena. Every local run used more GPU slots than its paired original run. Results describe automatic operation, with weak evidence for attribution to a single change.

* Pooling the 20 requests on each engine, decode was **175.51 → 194.37 tokens/s**, generated tokens per request second were 171.22 → 190.20, and final-text tokens per request second were 92.10 → 93.79. The local build generated 37,086 tokens vs 32,549 and needed 194.99 vs 190.10 seconds. It won two of four decode pairs. The paired change of +10.19% has an exploratory 95% interval of −2.31 to +22.69%. [Pooled counts](evidence/finish-sustain.json) · [Process rows](evidence/finish.csv)
* Eight local and four original requests reached 200 during decode. Only one original five-task sweep reached 200. No complete sweep did so including prompt processing. With 2.0434 generated tokens per window, the local path would have to save 0.296 ms from 10.513 ms per window. Even eliminating the entire measured preparation span would give about 198.4 tokens/s at fixed acceptance. This estimate uses the observed work mix. [Timing components](evidence/finish-path.json)
* Gaps of 100 ms or more occurred 98 times in 31,702 original intervals and once in 36,222 local intervals. The single local gap, 796.52 ms during coding in pair 4, exceeded the worst original gap of 235.29 ms. It began 5.388 seconds into the request. The process had zero hard faults. PCIe receive traffic fell sharply near this event while the sampled core stayed at 1,905 MHz. Mean preparation for the request was 1.23 ms over 731 windows. The aggregate counters cannot identify the cause of this individual pause. No ETW recording was active in these rated runs. [Worst gaps and nearby samples](evidence/finish-tails.json) · [Matched-budget gaps](evidence/dailyfixedp-tails.json)

## Where time goes

* In two diagnostic traces all 1,052 preparations of at least 1 ms coincided with delayed model-table reads. The PLE table uses unbuffered I/O. Its small reads are distinct from mapped expert faults. In a separate, faster ETW recording, median NVMe issue-to-completion latency was 174 µs. The xperf service-time field had a median of 3 µs. That trace had no model hard faults. The length matrix did have substantial process hard faults with the reduced expert memory budget. [Custom timers](evidence/timers.json) · [Windows trace](evidence/profile-20261212-213350-summary.json)
* In the Windows trace, the host and seven busiest workers were runnable but off CPU for a combined wall-time union of 3.53% across 1,196 complete windows. The two slow preparations show distinct mechanisms. In the 3.055 ms case, 24 reads ran over 1 ms and the host was blocked for 2.883 ms. In the 4.927 ms case, none ran over 1 ms and the host was ready for 4.709 ms before Windows rescheduled it. Overlap is by window. The trace cannot assign all waiting time to a particular device. [Scheduler analysis](evidence/profile-20261212-213350-scheduler.json)
* The graphics trace matched 21,406 ordinary packets plus 162 signals to their completions across the engine's queues. Submission to completion took a median 107.5 µs for ordinary packets. The p95 and p99 were 7.86 and 11.22 ms. Driver event 450 followed a matching submission by a median 9 µs. No matched packets had preemption or timeout flags. The engine had outstanding packets throughout both long host waits. Packets may include GPU work, dependencies or active waits, so these spans cannot isolate WDDM scheduling latency. [Queue analysis](evidence/profile-20261212-213350-wddm.json)
* The local build directs PLE tickets with at most 16 rows to the verified SATA replica and bulk reads to NVMe. On the matched everyday set, mean preparation weighted by verification windows fell from 1.113 to 0.066 ms. When the primary was fast, individual stock runs were already near 0.01 ms. Sustained throughput and reduced variation justify keeping the 20.27 GiB replica for the opt-in build. The original model stays intact.
* Each local verification window produced 2.116 tokens in 11.925 ms on average. Verification took 9.812 ms, drafting 1.193 ms, adaptive waiting and joining 0.829 ms, and commit and emission 0.083 ms. Preparation is part of verification. The host waiting for the GPU includes GPU execution. Removing all preparation and adaptive wait time at unchanged draft acceptance gives a hypothetical 191.84 tokens/s. The 200 target requires 10.580 ms per window at this acceptance rate. [Window breakdown](evidence/dailyfixedp-path.json)
* At 120K prompt tokens, the instrumented run measured 30.527 s of prefill. The gate/up matrix multiplication phase took 21.7% of the GPU timeline, QSA selection 11.8%, the GDN phase 11.4% and QSA attention 10.0%. The PLE phase was 0.82%. Host work and copy streams overlap. The 32K follow-up reused 32,764 tokens and read the rest in 129 ms. The length matrix shows no clear total-time improvement. [Prefill events](evidence/pftime-prefill.json)
* Strata already used CUDA Graphs, overlapped I/O, an eight-core worker arrangement, fused and staged prompt paths, MTP and adaptive placement. Host graph launches took roughly 19–21 µs in the instrumented runs. CUPTI wait-only kernels occupied about 4% in two fast traces. Uncovered gaps were about 14–15% of each observed CUDA span. Those gaps can include dependencies and host work. Exact WDDM delay and instruction-level GPU occupancy remain unresolved. Nsight Systems and Compute were unavailable. [Primary trace](evidence/overlap-primary.txt) · [Split trace](evidence/overlap-split.txt)

### Which experiments earned a place in the build?

Only the split I/O path entered the opt-in binary. It leaves expert selection, draft verification, projection, model files and numerical kernels untouched. The other experiments are retained as source patches or diagnostics for reproducibility.

| Experiment | Observation and decision |
| --- | --- |
| [NVMe and SATA split](evidence/storage.csv) | In the two short full-arena runs the local primary path varied from 149.48 to 191.40 decode tokens/s. Adding the second drive gave 194.22 and 199.18. The two-run screen prompted the six-pair daily comparison. The SSD keepalive failed to show a consistent gain. |
| [Worker reuse, swap rotation, CPU placement, control projection and SM86 reductions](evidence/screen.csv) | Twenty processes tested ten variants. Some overlapped index creation or compilation. The promising fused MoE combine was retested on the split path without that extra activity, where median decode went from 196.70 to 193.37. None qualified for deployment. |
| [Vectorized expert copies](evidence/fetch-unit.txt) | An SM86 kernel used 22 registers vs 54 previously. Its best tested launch size shaved about 9 µs from the median synthetic graph, winning 15/24 comparisons. The other three sizes lost on median. The scale of the effect and the synthetic workload were insufficient to justify a production change. |
| [Predictive lookahead and cache placement](evidence/normalp-replay.json) | A live diagnostic reported 54.2% coverage at 25.3% precision, with 4.23 ms of work per window on a separate thread. Reusing the previous window's missing experts in the initial offline replay covered just 1.12% of the next misses. No routing decisions were changed. |
| [Speculative decoding and synchronization](evidence/dailyfixedp-path.json) | The existing multi-token path produced over two tokens per verification window in the matched daily run. Different draft or acceptance rules could change the response. The release preserves both. |
| [Prompt and KV reuse](evidence/pftime-prefill.json) | The 32K follow-up demonstrated reuse. The experimental gated QSA prompt path in this source revision requires FP16 pools and is unsuitable for the requested INT8 KV cache. The existing fused and staged kernels remain active. |

A second [cache replay](evidence/bounded-replay.json) compared eight placement rules over 1,899,520 fixed routed expert choices in 2,283 generation windows from four traces. Reducing the swap limit, increasing the minimum gain, changing the decay or using plain frequency each reduced the modeled hit rate. Allowing an eviction in a different layer gained **0.76–0.95 percentage points** over the simulated layer-local policy. In the actual engine, the pending swap structure uses one layer ID for both experts. The replay omits the cost of remapping, transfer completion and dependencies. This is a lead for a future experiment, with no established end-to-end benefit.

These tests do not exhaust the possible CUDA kernel designs. There is no controlled full-application result for a new persistent GPU kernel, a new attention implementation or a replacement for the existing CUDA Graph path.

## Quality and stability

| Test | Result |
| --- | --- |
| Fixed draft policy and static placement | All six response hashes, draft counts and [62,000 ordered expert records](evidence/exactp-replay.json) matched. Two answers reached the diagnostic limit. |
| Forced token sequence | [35 verifier window hashes and 84 verified rows](evidence/logits1.json) matched, including argmax and routing dumps. Dense logits were unavailable. |
| Top-five API scores | [527 selected tokens and 2,635 alternative scores](evidence/top5.json) matched exactly at returned precision. |
| Adaptive scheduling | Full response hashes including reasoning matched 7/30 on matched everyday prompts and 19/54 on the length matrix. Responses vary even among repetitions of the same engine. |
| Function choice and arguments | Both engines passed 6/6 in the length matrix, 6/6 with fixed everyday memory and 4/4 in automatic mode. No real tool executed. |
| JSON | Both passed 5/6 raw 1K JSON cases. Raw tool-result JSON passed 2/6 each in fixed everyday tests, 1/6 original and 4/6 local in the length matrix, and 2/4 original and 0/4 local in automatic mode. All these JSON cases passed after removing Markdown formatting. |
| Coding and math | All 8K deduplication functions matched reviewed syntax trees. Both engines gave the correct first-line number in 4/6 grid problems, neither consistently followed the bare-integer request. The everyday checks only verify output features. |
| Retrieval | Both found ORCHID on all 32K and 120K trials. Exact 32K format passed 2/6 original and 0/6 local. Every 120K answer included the extra label FINAL. Both passed the follow-up cost and 64K correction after formatting. |
| GPU and disk integrity | [14 GPU patterns](evidence/memory.txt) on 6 GiB gave zero mismatches over 84 GiB compared. [Three 288-read tests](evidence/release-io.txt) passed with normal reads, a corrupt test index and a missing replica. |
| Managed local gate | [Streamed 703, lookup_record with A-17 and MAPLE at 126,051 input tokens](evidence/release-smoke.txt). The separate homelab VM, live messaging and external tool execution were left untouched. |

The first [managed session](evidence/managed1-summary.json) submitted 25 requests over 203.645 seconds, generating 33,998 tokens without a restart or token-count discrepancy. The engine reported 351,668 verified secondary reads and 21,683 primary reads across the session and smoke checks, with zero retries. Only 24 requests finished naturally. The last Lithuanian answer stopped at 4,096 tokens, causing the test to return failure. [Runtime totals](evidence/managed-runtime.txt)

In the 8,192-token follow-up all 40 requests finished. The Lithuanian answer used 3,517–5,430 tokens on the original and 5,014–5,638 locally. Both returned correct tool arguments 4/4. Tool-result JSON parsed without cleanup 0/4 on the original and 1/4 locally. After removing formatting both passed 4/4. Raw response hashes matched in 3/20 paired requests. [Follow-up checks](evidence/finish-quality.json)

[Length matrix checks](evidence/matrixp-quality.json) · [Matched everyday checks](evidence/dailyfixedp-quality.json) · [Automatic checks](evidence/daily-quality.json) · [Numerical test code](probabilities.py)

## GPU tuning

Both the custom core curve and +110 memory offset were applied by the owner partway through testing. The later [fixed-budget comparison](evidence/dailyfixedp-power.json) recorded 9,361 MHz memory in all 4,059 long-reply samples. On the local build the median core clock was 1,905 MHz at 68°C. The power-limit flag appeared in 336 of 2,042 samples, with no thermal flags. The [automatic follow-up](evidence/finish-power.json) recorded 9,361 MHz memory in all 3,211 samples. On the local arm 309 of 1,648 samples had a power-limit flag and none had a thermal flag. During the separate [126,051-token managed request](evidence/managed-power.json), 174 of 179 samples showed a power-limit event and one showed a thermal event. A flag count measures snapshots, not the exact fraction of time affected. [NVIDIA explains these clock event reasons](https://docs.nvidia.com/deploy/nvidia-smi/index.html).

The screenshot showed a shelf around 1,845 MHz at 900 mV with a later rise to about 1,920 MHz. It doesn't establish a 900 mV ceiling or the actual voltage under load. For reliability, my recommendation is to test the original memory offset and evaluate any core undervolt separately for power and heat. The [MSI guide](https://www.msi.com/blog/msi-afterburner-overclocking-undervolting-guide?pubDate=20251106) recommends stability testing. These tests compare engines and cannot establish a GPU-tuning speedup. I made no voltage, clock, fan, power or driver changes.

The evidence leaves three questions open. It cannot establish a hardware ceiling, identical adaptive outputs or an improvement for every task. Detailed GPU scheduling delays, multi-hour stability and live Hermes traffic remain unverified.
