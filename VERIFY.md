# Verify the published results

## Benchmark arithmetic

From the repository root, run with Python 3.11 or newer.

```powershell
python tests/check_evidence.py
```

This recalculates pooled decode throughput, request throughput, total request time, and the largest streaming gap from the 12 process rows in the main comparison. It also checks the 546 per-request rows against the process and endurance records and recomputes the [reported peaks](PERFORMANCE.md). The released evidence consists of derived measurements. Raw machine-wide ETW captures and original run logs were kept private.

## Windows I/O checks without a GPU

Use an x64 Visual Studio Developer Command Prompt with the C++ toolchain, Git, and Python 3.11 or newer. Use a local disk with 4 KiB unbuffered I/O alignment. The runner verifies the pinned upstream ZIP, applies the release patch in a temporary directory, builds the existing C++ I/O test and CRC32C indexer, then creates a synthetic input with a partial last page.

```bat
curl.exe -fL https://codeload.github.com/Niko1221/Strata/zip/84b1e8307f54 -o strata-upstream.zip
python tests/synthetic_io.py strata-upstream.zip
```

The test compares every completed read to the primary file and checks three cases.

| Case | Expected outcome |
|---|---|
| Valid replica | 72 primary and 216 replica completions |
| Invalid checksum index | 288 primary completions after fallback |
| Missing replica | 288 primary completions with the replica unavailable |

These are correctness checks for the I/O path. Use the [benchmark procedures](REPRODUCE.md) for GPU performance measurements.
