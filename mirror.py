"""Opt-in split PLE on this machine. Only the diagnostic E arm changes an argument."""
from pathlib import Path
import hashlib, json, os

HERE=Path(__file__).resolve().parent
NAME="Qwen4-35B-A3B-UD-Q6_K_XL-00002-of-00002.gguf"
PRIMARY=Path(os.environ["LOCALAPPDATA"])/'Strata/Strata-data/models/qwen4-35b-a3b'/NAME
SECONDARY=Path("E:/LocalAI-Strata")/NAME
INDEX=HERE/'runtime/ple-crc.bin'
SIZE=21760487616
STAMP=639325159765527368
HASH="537FAC733DD303202D4D13E517FD27EB0726B4E6452A45AE6540FA5DB067BA0E"
INDEX_SHA="15EF875AD4FD3B356FAE085A4F393F3C63F930801454607E9F066091888CF999"

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest().upper()

def check(full=False):
    for p in (PRIMARY,SECONDARY):
        s=p.stat()
        if (s.st_size != SIZE or (s.st_mtime_ns//100+621355968000000000)!=STAMP
            or p.resolve()!=p.absolute() or (full and digest(p)!=HASH)):
            raise ValueError(f'PLE shard has changed at {p}')
    if digest(INDEX)!=INDEX_SHA:raise ValueError("Invalid PLE page index")
    return dict(LOCALAI_PLE_SOURCE=str(PRIMARY),LOCALAI_PLE_MIRROR=str(SECONDARY),LOCALAI_PLE_INDEX=str(INDEX))

if __name__=="__main__":
    check(True)
    print("Both shards and the CRC32C index match the pinned SHA-256 values.")
