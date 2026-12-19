"""Fetch the pinned 2025 station archive with resumable HTTP ranges."""
import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from subprocess import run

URL = "https://api.github.com/repos/Vonter/india-cpcb-aqi/releases/assets/899361595"
SIZE = 468131764
SHA = "b59ef7eea21e6a0660de714931dd2e203a106e811e39ecb9915c090f87457bae"
OUT = Path("data/raw/2025.parquet")
STEP = 16 * 1024 * 1024


def fetch(start):
    end = min(start + STEP, SIZE) - 1
    part = OUT.with_suffix(f".{start}.chunk")
    if not part.exists() or part.stat().st_size != end - start + 1:
        run(["curl", "-fsSL", "--retry", "3", "--max-time", "120",
             "-H", "Accept: application/octet-stream", "--range", f"{start}-{end}",
             URL, "-o", str(part)], check=True)
    if part.stat().st_size != end - start + 1:
        raise ValueError(f"Unexpected range length for {start}")
    return part


def verify(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != SHA:
        raise ValueError("Archive checksum mismatch. Inspect release and cached chunks.")
    print("Verified", SHA)


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():
        verify(OUT)
    else:
        with ThreadPoolExecutor(max_workers=4) as pool:
            chunks = list(pool.map(fetch, range(0, SIZE, STEP)))
        tmp = OUT.with_suffix(".assembling")
        with tmp.open("wb") as stream:
            for chunk in chunks:
                stream.write(chunk.read_bytes())
        verify(tmp)
        tmp.replace(OUT)
        for chunk in chunks:
            chunk.unlink()
