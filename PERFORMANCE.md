# Peak and sustained throughput

These are historical single-stream measurements on a 10 GB RTX 3080 with Qwen4-35B-A3B GSQ-RCO IQ3_XXS, INT8 KV cache, and a 131,072-token context limit. Generated tokens include reasoning. Decode throughput uses the engine's generation time. Request throughput includes prompt processing and streaming from the local client. Session throughput also counts time between requests.

## Single-request records

| Recorded result | Build | Tokens | Decode | Across the request | Finish |
|---|---|---:|---:|---:|---|
| Highest decode rate across the scored suites | Experimental split reader and fused MoE combine | 640 | **234.26** | 213.16 | Length cap |
| Highest released split-reader decode rate | Released split reader | 800 | **232.49** | 217.74 | Length cap |
| Highest released split-reader decode rate with an answer | Released split reader | 637 | **221.18** | 206.06 | Complete |
| Highest released split-reader request throughput with an answer | Released split reader | 2,084 | 220.72 | **216.06** | Complete |
| Highest vendor decode rate across the scored suites | Vendor | 800 | 227.47 | 213.28 | Length cap |
| Highest vendor request throughput with an answer | Vendor | 1,940 | 224.82 | 218.10 | Complete |

Both split-reader peak runs reached their token limits during reasoning and returned zero final-text tokens. The fused MoE experiment remained separate after a follow-up test failed to show a consistent benefit. The vendor and split-reader maxima came from different requests or runs. Use the matched comparison below to estimate the benefit of the patch. [Per-request measurements](evidence/request-rates.csv) · [Experimental storage comparisons](RESULTS.md#which-experiments-earned-a-place-in-the-build)

## Workloads and sustained performance

| Scope | Decode tokens/s | Request tokens/s | Notes |
|---|---:|---:|---|
| Matched baseline, 30 requests | 160.84 | 155.87 | 242.84 s total request time |
| Matched split reader, 30 requests | **177.45** | **172.14** | 243.04 s total request time |
| Automatic-cache follow-up, split reader, 20 requests | 194.37 | 190.20 | Cache slots differed between engines |
| Endurance, 20 coding requests | 206.83 | 203.33 | 20/20 finished and reached 200 during decode |
| Endurance, 20 arithmetic reasoning requests | 213.55 | 198.84 | 20/20 finished and reached 200 during decode |
| Endurance, all 100 mixed requests | 189.04 | 184.00 | **181.43** across the entire session including time between requests |

The matched suite uses the same prompts, sampling parameters, expert RAM budget and cache slots. Decode improved 10.3%, with a median five-request run of 39.21 s for the vendor and 41.04 s for the split reader. The split reader generated more tokens. All 20 endurance cycles stayed below 200 tokens/s across request time. The 100-request session checked synthetic tool arguments and basic response properties. Four of 20 tool follow-ups were valid JSON without cleanup. [Detailed A/B results](RESULTS.md#controlled-comparison-with-the-original) · [Endurance summary](evidence/managed100-summary.json)

## Long context

The published matrix covers 1K through 120K prompt tokens, with 108 requests including follow-ups and synthetic tool calls. At 122,880 input tokens, median time to the first streamed payload was **30.63 s vendor / 30.39 s split**. A separate local gate smoke test successfully retrieved a reference from a 126,051-token prompt. [Long-context results](RESULTS.md#other-comparisons) · [Smoke check](evidence/release-smoke.txt)

## Evidence

The [request CSV](evidence/request-rates.csv) contains timing and token counts for 446 scored benchmark requests plus the 100-request endurance session. It records the suite, process, request ordinal, build, and finish reason. Endurance rows leave final-text token counts blank because that test recorded answer length in characters. The export contains derived counters from the original logs. [Verify the figures locally](VERIFY.md)
