"""Start the SM86 build under the installed Strata owner. No change to the stock profile."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ["LOCALAPPDATA"]) / "Strata"
TERM = ROOT / "terminal/current"
LIB = ROOT / "components/shapes/q4_lite/engine/0.1.77-windows-x86_64-cuda-cuda13"
STEM = "qwen4-gsq-rco-uncensored-128k"
BASE = ROOT / "launch" / (STEM + ".json")
CHOICES = BASE.with_suffix(".choices.json")
BIN = HERE / "bin/strata.exe"
CONFIG = HERE / "runtime/qwen4-sm86.json"
PROFILE = "localai-3080-qwen4-128k"
SERVER = {"host": "127.0.0.1", "port": 8080, "parallel": 1}
EXPERIMENTS = dict(LOCALAI_WORKER="1", LOCALAI_CVEC="1", LOCALAI_PLE_SMT="1",
             LOCALAI_PLE_SHORT="1", STRATA_EXCHANGE_ROTATE="1", LOCALAI_BOUNDED_ROTATE="1",
             LOCALAI_MOE_86="1", LOCALAI_PLAN_86="1", STRATA_FUSE_WAIT="2")
ENV = dict(os.environ, PYTHONNOUSERSITE="1", PYTHONUTF8="1", PYTHONUNBUFFERED="1")
for key in ("LOCALAI_PLE_SOURCE","LOCALAI_PLE_MIRROR","LOCALAI_PLE_INDEX"):
    ENV.pop(key,None)
ENV.pop("PYTHONHOME", None)
ENV.pop("PYTHONPATH", None)
ENV["PATH"] = str(LIB) + os.pathsep + ENV["PATH"]
CMD = [str(TERM / "python/python.exe"), str(TERM / "strata.py")]

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest().upper()

def cli(*args):
    p = subprocess.run([*CMD, *args, "--output", "json"], cwd=TERM, env=ENV,
                       capture_output=True, encoding="utf-8", timeout=30)
    require(p.returncode == 0, (p.stderr.strip() or p.stdout.strip())[:400])
    return json.loads(p.stdout)

def check():
    require((TERM / "VERSION").read_text().strip() == "0.1.78", "Strata Terminal version changed")
    require(sha(LIB / "strata.exe") == "B0D4E9BCA17A823753905D8AA49218FDB7F7FCAD15318150362C542C8D4816F3",
            "installed engine changed")
    require(sha(BIN) == (HERE / "bin/strata.sha256").read_text().strip().upper(), "SM86 checksum mismatch")
    require(sha(CHOICES) == "E00B06A735E1546B5606309558C1E2D865F1DA42CB5464718A03C63DA31BA537",
            "preset choices changed")
    gpu = subprocess.check_output(["nvidia-smi", "-i", "0", "--query-gpu=name,compute_cap,memory.total",
                                   "--format=csv,noheader,nounits"], text=True, timeout=10)
    name, cap, mem = [x.strip() for x in gpu.split(",")]
    require(name.endswith("RTX 3080") and cap == "8.6" and 9900 <= int(mem) <= 10300 and os.cpu_count() == 16,
            "hardware differs from 3080 10 GB / 16 threads")
    cfg = json.loads(BASE.read_text(encoding="utf-8-sig"))
    sys.path.insert(0,str(HERE))
    import mirror
    require(Path(cfg["args"][cfg["args"].index("--ple-gguf")+1]) == mirror.PRIMARY, "PLE shard changed")
    ENV.update(mirror.check())
    require(cfg["model_name"] == "qwen4-35b-a3b-gsq-rco-iq3_xxs" and cfg["arch"] == "qwen4exp_q4_lite"
            and cfg["exe"] == "component:strata-q4-lite" and cfg["gpu"] == 0, "model or backend changed")
    stock = cli("runtime", "start", "--profile", "launch-" + STEM, "--plan")["plan"]["launch"]
    require(Path(stock["source_config"]) == BASE and all(stock["effective"][k] == v for k,v in SERVER.items()),
            "stock profile was reconfigured")
    cfg.update(exe=str(BIN), lib_dirs=[str(LIB)], log=str(CONFIG.with_suffix(".engine.log")))
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(cfg, indent=2, ensure_ascii=False).encode("utf-8")
    if not CONFIG.exists() or CONFIG.read_bytes() != data:
        with tempfile.NamedTemporaryFile(dir=CONFIG.parent, delete=False) as f:
            f.write(data)
        os.replace(f.name, CONFIG)
    profiles = cli("profile", "list")["profiles"]
    entry = next((p for p in profiles if p["id"] == PROFILE), None)
    if entry is None:
        cli("profile", "create", PROFILE, "--from-config", str(CONFIG))
        cli("profile", "set", PROFILE, *(f"{k}={v}" for k,v in SERVER.items()))
    else:
        require(Path(entry["source_config"]) == CONFIG, "profile name already taken")
    plan = cli("runtime", "start", "--profile", PROFILE, "--plan")["plan"]["launch"]
    require(Path(plan["engine_exe"]) == BIN and plan["effective"] == stock["effective"]
            and plan["engine_argv"] == stock["engine_argv"], "different model or server arguments")
    print(f"Verified {PROFILE} | {name} | {cfg['model_name']} | 127.0.0.1:8080", flush=True)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="prepare and verify the profile without starting the model")
    args = ap.parse_args()
    if not args.check:
        with socket.socket() as s:
            s.settimeout(1)
            if s.connect_ex(("127.0.0.1", 8080)) == 0:
                sys.exit("Port 8080 is already in use. The existing server has been left alone.")
    try:
        check()
    except (OSError, ValueError, KeyError, ImportError, IndexError, TypeError, subprocess.SubprocessError) as err:
        print(f"SM86 preflight failed. {err}", file=sys.stderr, flush=True)
        sys.exit(42)
    if not args.check:
        sys.exit(subprocess.call([*CMD, "runtime", "start", "--profile", PROFILE, "--wait", "180"], cwd=TERM, env=ENV))

