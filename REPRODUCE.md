# Reproduce the local measurements

Start with [the offline checks](VERIFY.md) for a clean checkout. The commands below document the original test environment. Full inference runs require the pinned Strata installation and a compatible local model, tokenizer, and preset. The launcher checks the original preset and shard metadata. Readers adapting the setup should supply their own verified paths and configuration. The gate and live deployment scripts belong to the original workstation. The paired inference harness and the standalone I/O check can run independently of that gate.

Run these commands from this folder in PowerShell 7. A normal session suffices except for kernel WPR recording. Stop any running model before using the GPU. These are local-only tests, including the mock order tool. No login, VM access, external tool calls, live messaging, registry change, clock override, or global script-policy change is required.

## Verify the installed files

~~~powershell
$py = "$env:LOCALAPPDATA\Strata\terminal\current\python\python.exe"
$b = "$env:LOCALAPPDATA\LocalAI-Build\sm86"
& $py -I -B .\launch.py --check
& $py -B .\mirror.py
.\test-io.cmd
.\tests\rollback.ps1
.\build.ps1 -CheckOnly
~~~

The mirror check reads both 20.27 GiB files. Run it outside measurements. To provision a missing duplicate explicitly, use **.\provision.ps1 -Copy**. It refuses to overwrite an existing file. To regenerate only the missing page index with both shards present use **.\provision.ps1**. The C++ indexer uses unbuffered sequential reads, with one CRC32C per 4096 bytes including the last partial page. The expected hash is pinned to this model. Use **.\test-io.cmd** to retest fallback without modifying a shard. Its corruption test creates a temporary wrong index.

## Rebuild

Prerequisites are the existing VS 2022 Community C++ tools with CMake and Ninja, Git, Python 3, PowerShell 7, Windows tar and curl. NumPy in the system Python is used by the offline ETW, route and timer analyzers. The API driver uses the installed Strata Python and tokenizer. The [build driver](build.ps1) checks SHA-256 on the upstream archive and individual CUDA 13.0.2 archives, then uses [verify-tree.py](verify-tree.py) to validate the upstream source against the chosen patch set. The CUDA installer does not run. Existing archives are reused under %LOCALAPPDATA%\LocalAI-Build\sm86.

~~~powershell
.\build.ps1
.\build.ps1 -Variant Screen
.\build.ps1 -Variant Split
.\build.ps1 -Variant Baseline
~~~

The first command produces **release.exe** and runs the I/O tests. The other three commands are only for reproducing historical comparisons. They use independent build directories and write **v4.exe**, **candidate.exe** and **unmodified-sm86.exe**. Screen applies sm86.patch. Split adds split.patch to Screen. The release applies only release.patch to the archive. Rebuilds can differ in PE timestamps and compiler metadata. **.\build.ps1 -Install** replaces only the local copy in bin after validation. The installed vendor component is never overwritten.

## Run a paired experiment

~~~powershell
.\suite.ps1 -Suite matrixp
.\suite.ps1 -Suite daily -Blocks 4
.\suite.ps1 -Suite dailyfixedp
.\suite.ps1 -Suite finish
.\suite.ps1 -Suite steadyfull
.\suite.ps1 -Suite exactp
.\suite.ps1 -Suite normalp
.\suite.ps1 -Suite storage
.\suite.ps1 -Suite screen
~~~

Each command creates a new timestamped label. To resume an interrupted plan, specify its original **-Label** and block count. Completed runs remain in place. The harness keeps an interrupted folder under a timestamped suffix. It refuses a changed plan under the same label. The system should stay idle during measurements. The harness refuses to start alongside a busy GPU and rejects a different full/partial residency mode for fixed comparisons.

| Suite | Purpose |
| --- | --- |
| matrixp | Six blocked pairs, nine streamed requests each. 1,024, 8,192, 16,384, 32,768, 65,536, 122,880 prompt tokens verified by the engine, plus a follow-up, tool selection and synthetic tool-result continuation. |
| daily | Automatic production cache and memory selection. Coding, reasoning, Lithuanian explanation, tool call and follow-up. A 4,096-token ceiling allows final answers. Check actual residency and cache size before attributing differences. |
| dailyfixedp | Six blocked pairs, same five daily prompts, 3,773 effective slots on this build, 0.30 PCIe and 7.70 GiB resident budget. The optional dailyfixed variant requires a full arena. |
| finish | Four shuffled pairs with automatic sizing. Five requests including the Lithuanian case previously capped in cycle 5 of managed1. Both engines have an 8,192-token request limit. This replay uses the saved managed1 request hash to verify the prompt. |
| steadyfull | Six pairs with a full expert arena, matched expert slots and PCIe fraction. Four generation tests with an 800-token ceiling. High-effort reasoning can exhaust this budget. An optional steady variant fixes a smaller RAM budget. |
| exactp | Identical deterministic-mode diagnostics with a fixed draft policy, adaptive placement disabled and a 384-token ceiling. Compare the full raw responses, ordered expert IDs, accepted and offered drafts. |
| normalp | Normal scheduling plus a diagnostic lookahead arm. Trace writes perturb runtime, so use only for diagnosis. |
| storage | The original, local primary, split, split plus fused MoE, and a 4 ms keepalive. Full expert arena required. |
| screen | Independent experimental arms under a fixed RAM budget. All use E for direct table reads. |

The default generation test uses the same requests, temperature zero, seed 42, high effort and warmup in every process. Read [lab.py](lab.py) and [workloads.py](workloads.py) for exact requests. The harness records request SHA-256 including prompts and settings, output hashes, usage, actual expert slots, residency, engine timings, counters and the shuffled plan. Prompt text is synthetic. Hash comparisons include normalized tool arguments, content and reasoning and exclude volatile HTTP identifiers. The driver never executes model-generated code. Forcing a test mode, including the 0.30 PCIe share, is confined to the harness. The daily and finish suites use the original dynamic sizing policy.

To rebuild the reports, substitute the desired completed label. **--live** on examine.py prints only whole processes completed so far. The primary units for variance and resampling are fresh processes and paired blocks. The CSV gives one row per process and the JSON includes per-case summaries. A 95% paired percentile bootstrap for four or more blocks describes the observed variation. A small number of blocks and correlated disk behavior limit inference. An early stop or a different amount of reasoning changes the amount of work.

~~~powershell
& $py -B .\examine.py matrixp
& $py -B .\quality.py matrixp
& $py -B .\profiling\critical.py matrixp
& $py -B .\profiling\power.py daily dailyfixedp steadyfull finish
python -B .\profiling\replay.py exactp --compare-only
python -B .\profiling\replay.py normalp
python -B .\profiling\bounded.py
& $py -B .\profiling\sustain.py daily dailyfixedp steadyfull matrixp finish
& $py -B .\profiling\tails.py dailyfixedp finish daily steadyfull matrixp
& $py -B .\tables.py dailyfixedp finish daily steadyfull matrixp storage screen exactp normalp
& $py -B .\chart.py
& $py -B .\audit.py
~~~

The audit compares each request hash and actual engine arguments across runs, allowing only the separate routing dump filenames to differ. It checks recorded modes, slots, binary identity per arm and usage. With no arguments it checks the original saved labels. Pass one or more fresh labels to check just those runs. The tables and chart commands regenerate evidence/TABLES.md and evidence/compare.html. The chart uses the recorded labels and private logs by default. To preserve the recorded results, run **& $py -B .\tables.py YOUR-LABEL --output repeat.md** and **& $py -B .\chart.py YOUR-LABEL** with the label of a new paired daily, dailyfixedp, finish, steadyfull or matrixp run. The latter writes evidence/rerun.html. Multiple labels can be passed together. Use a fresh name for each numerical check below. The first checks forced continuation, expert IDs and verifier fingerprints. A zero-byte dense logit file means the native path did not supply the values. The second compares the top five API probabilities and selected token score along the common output prefix. Both are separate, controlled diagnostics. They run local engines sequentially and need the GPU free.

~~~powershell
$tag = Get-Date -Format yyyyMMdd-HHmmss
& $py -B .\parity.py "oracle-$tag"
& $py -B .\probabilities.py "top5-$tag"
~~~

The bounded replay reads the normalp and exactp route dumps on this machine. It uses both logged window counts and logged route counts to separate generation from startup and prompt groups. Where several alignments are possible it retains their intersection for each request. It skips the warmup and the duplicate exactp trace. Each simulated policy starts with the same expert profile. The reference scores past usage every two retained windows and decays by 0.92, using at most 192 replacements with minimum candidate score 2 and gain 1.5. This models the replacement comparison in generate.cpp. It cannot reconstruct prefill placement, timing-dependent pending swaps, tie order, hardware concurrency, exact remapping or prediction costs. The simulated hits use all eight routed IDs per layer. The engine's reported denominator excludes certain PCIe fetches. The two percentages are not directly comparable.

Critical path estimates only subtract the chosen timed components at constant acceptance. GPU-reach includes overlapping execution. Do not add host spans, device spans, and copy-engine times. Stream gaps are intervals between SSE payload events, including reasoning. Tool argument deltas, special tokens, and speculative bursts do not necessarily correspond one-to-one to tokens. The p50, p95 and p99 labels describe client-visible pacing. Answer throughput retokenizes the final text only. It excludes tool arguments. Read bytes are process I/O counts, and sampled PCIe bytes are approximate, device-wide NVML integrals. Hard faults count the whole process. Only ETW attributes physical I/O to an individual file.

## Profiling and isolation

~~~powershell
.\test-memory.cmd
.\test-fetch.cmd
.\profiling\build-meter.ps1
$env:PATH = "$b\cuda\lib;$b\cuda\bin;$env:PATH"
$name = 'trace-' + (Get-Date -Format yyyyMMdd-HHmmss)
$loc = Join-Path $PWD "logs\$name"
& $py -B .\bench.py $name --cases code,lt,reason --tokens 384 --fixed partial --effort high --exe "$b\meter.exe" --env "LOCALAI_WINDOWS=$loc\windows.csv" --env "LOCALAI_KERNELS=$loc\device.tsv" --env "STRATA_DECODE_TIMING=1" --env "LOCALAI_CUPTI=2"
python -B .\profiling\summary.py $name
~~~

The meter is a separate image. Its diagnostic patch is generated against the current source, applied, compiled and reversed. The next normal build re-links from the restored source. The raw object directory after a meter build is diagnostic. The named release stays untouched. The first request warms up. The second request uses CUPTI and is excluded from untraced distributions. To test the replica path on the meter include LOCALAI_PLE_SOURCE, LOCALAI_PLE_MIRROR and LOCALAI_PLE_INDEX as separate **--env** pairs matching mirror.py. **test-fetch.cmd** is an isolated graph microbenchmark with mapped pages and guards. The proposed kernel is stored in fetch.patch and is excluded from release.patch.

The optional [capture.ps1](profiling/capture.ps1) is a short Windows kernel trace for this workstation. It records machine-wide events. In an elevated PowerShell 7 session run **.\profiling\capture.ps1**. Within ten minutes start the ordinary-user bench command above with a new label, remove LOCALAI_CUPTI and add **--wpr (Get-Content .\logs\capture-request.txt)**. WPR starts after the warmup and stops itself after 15 seconds. Do not run a rated comparison during collection. Use **python -B .\profiling\etw.py .\logs\profile-TIMESTAMP.etl $b** with the actual ETL name. Keep raw ETW and xperf outputs private. The reader selects meter.exe and the named GGUF. The first WPR trace happened to capture a fast interval.

## Verify the local integration

~~~powershell
.\optimized.cmd
& $py -B .\smoke.py --long
& $py -B .\soak.py "managed-$(Get-Date -Format yyyyMMdd-HHmmss)" --cycles 5
.\stop.cmd
~~~

Check the startup output before using stop.cmd. Only stop a managed test instance that this run started. The smoke check runs an isolated localhost instance of the existing model gate on a temporary port, streams an arithmetic request, requests a synthetic tool call, then checks a large input. It never invokes a real tool or connects to the live homelab VM.

The longer stability check uses **& $py -B .\soak.py managed100 --cycles 20 --limit 8192** with a fresh run label in place of managed100. Start the server once and stop it after the check. During this check an optional second terminal can use **& $py -B .\profiling\watch.py managed100** after the first request. Use the same new run label in both commands. The observer stops when the process exits, records approximate one-second samples at below-normal priority and reads whole-device counters for PhysicalDrive1 and PhysicalDrive2. In this session these are E and C respectively. Confirm drive mapping with Get-Partition. To summarize private samples again add **--replay**.

After stopping the test instance, copy the session log into the test folder with the same label. The analysis uses the last engine invocation, counts earlier checks separately and reconciles every measured request with its reported prompt, reuse and completion tokens.

~~~powershell
$label = 'your-new-run-label'
Copy-Item -LiteralPath .\runtime\qwen4-sm86.engine.log -Destination ".\logs\$label-engine.log"
& $py -B .\profiling\managed.py $label
~~~

The repeated-session check issues five requests per cycle through its private copy of the gate. It uses fresh order numbers, known synthetic tool results, coding, arithmetic and Lithuanian text. It checks the executable path and hash, the advertised context size, completion reasons and token counts. The code check looks only for a function, the arithmetic check for a stated number, and the Lithuanian check for nonempty text. No generated code is run.

## Additional diagnostics

**test-memory.cmd** requires the model stopped. It allocates a temporary region on GPU 0 and checks every returned word after each pattern. It leaves space for Windows and the display. Data outside the allocation and stability over a longer period are beyond this test.

Use the command below for a separate event-instrumented prefill run without other GPU work running. The event times include waits on the measured stream. Their sum and the host total overlap. Exclude these timings from the rated tests.

~~~powershell
$pf = "prefill-$(Get-Date -Format yyyyMMdd-HHmmss)"
& $py -B -u .\lab.py $pf --arms release+split --cases extract,turn,long --mode partial --limit 1536 --extra STRATA_PREFILL_TIMING=1
& $py -B .\profiling\prefill.py $pf
~~~

After the offline ETW analysis above, use the matching ETL stem and the label of the metered process in the following command. The reader needs the 64-bit Windows SDK, xperf summaries from etw.py and matching raw QPC values in the same machine session. It reads the saved ETL without enabling a provider. The parser uses the [CSwitch](https://learn.microsoft.com/en-us/windows/win32/etw/cswitch) and [ReadyThread](https://learn.microsoft.com/en-us/windows/win32/etw/readythread) event layouts. A thread switched out in the ready state counts until rescheduled. For a blocked thread only time from a recorded ready event until dispatch counts. Intervals are combined across the active threads within complete measured windows, skipping gaps between requests. These intervals can overlap productive CPU, GPU and I/O activity. They do not measure an equivalent amount of recoverable time.

~~~powershell
.\profiling\scheduler.cmd profile-20261212-213350 meter-WPR
.\profiling\wddm.cmd profile-20261212-213350 meter-WPR
~~~

The second command reads Windows graphics queue packets offline. It resolves the engine's devices, contexts and queues, then pairs submissions with completions by handle, sequence and packet. Elapsed time can include dependencies and GPU execution. The C++ parser rejects unknown layouts or dropped events. It uses the event versions on this Windows 11 installation.

For the NVML sample during the long gate request, start **& $py -B .\profiling\managed-power.py new-run** in another terminal first. Run **& $py -B .\smoke.py --long *> .\logs\new-run.log** in PowerShell 7 from this folder. Use a fresh name each time. The sampler watches the two printed markers around the long input. To verify the original captured samples offline, use **& $py -B .\profiling\managed-power.py managed-power --replay**. The private raw sample files stay in logs.
