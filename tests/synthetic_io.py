"""Compile and exercise the release I/O backend without CUDA or model files."""

import argparse
import hashlib
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import tempfile
import zipfile


root = Path(__file__).resolve().parents[1]
revision = "Strata-84b1e8307f54"
archive_hash = "fc8ac0bad69eb562605ffe62e8dda8912db1c42d13a4eb3ce3d009b2407d162e"


def compile_fixture(archive_path, directory):
    with archive_path.open("rb") as archive_file:
        if hashlib.file_digest(archive_file, "sha256").hexdigest() != archive_hash:
            raise SystemExit("The upstream archive does not match the pinned SHA-256.")
    patch = root / "release.patch"
    targets = [line[6:] for line in patch.read_text(encoding="utf-8").splitlines()
               if line.startswith("--- a/")]
    with zipfile.ZipFile(archive_path) as archive:
        paths = {f"{revision}/{name}" for name in targets}
        paths.update(name for name in archive.namelist()
                     if name.startswith(f"{revision}/engine/include/") and not name.endswith("/"))
        for path in sorted(paths):
            archive.extract(path, directory)
    source = directory / revision
    engine = source / "engine"
    subprocess.run(["git", "apply", "--whitespace=nowarn", patch], cwd=source, check=True)
    flags = ["cl.exe", "/nologo", "/std:c++20", "/EHsc", "/O2", "/D_CRT_SECURE_NO_WARNINGS"]
    subprocess.run([*flags, f"/I{engine / 'include'}", root / "tests/direct.cpp",
                    engine / "src/platform/direct_file.cpp", "/Fe:direct-test.exe"],
                   cwd=directory, check=True)
    subprocess.run([*flags, root / "tests/page_index.cpp", "/Fe:page-index.exe"],
                   cwd=directory, check=True)


def run_cases(directory):
    primary = directory / "primary.bin"
    mirror = directory / "mirror.bin"
    index = directory / "pages.bin"
    primary.write_bytes(random.Random(42).randbytes(4 * 1024 * 1024 + 721))
    shutil.copy2(primary, mirror)
    subprocess.run([directory / "page-index.exe", primary, index], check=True)
    bad_index = directory / "bad-index.bin"
    bad_index.write_bytes(bytes(index.stat().st_size))
    env = dict(os.environ, LOCALAI_PLE_SOURCE=str(primary), LOCALAI_PLE_MIRROR=str(mirror),
               LOCALAI_PLE_INDEX=str(index))

    def run(label, **overrides):
        test = subprocess.run([directory / "direct-test.exe"], env={**env, **overrides},
                              capture_output=True, text=True, timeout=30, check=True)
        output = test.stdout + test.stderr
        print(label, output, sep="\n", end="")
        assert "PASS 288 IOCP completions" in output, output
        return output

    assert "primary=72 secondary=216 retries=0" in run("Valid replica")
    corrupt = run("Invalid CRC index", LOCALAI_PLE_INDEX=str(bad_index))
    assert re.search(r"primary=288 secondary=0 retries=[1-9]\d*", corrupt), corrupt
    missing = run("Missing replica", LOCALAI_PLE_MIRROR=str(directory / "missing.bin"))
    assert "split active" not in missing, missing


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Pinned Strata source ZIP")
    args = parser.parse_args()
    if not shutil.which("cl.exe"):
        raise SystemExit("Run from an x64 Visual Studio Developer Command Prompt.")
    with tempfile.TemporaryDirectory(prefix="strata-io-") as workdir:
        directory = Path(workdir)
        compile_fixture(args.archive.resolve(), directory)
        run_cases(directory)
