"""Run the pinned Qwen3 Instruct GGUF locally for one site build. Python 3.12+."""
from __future__ import annotations

import atexit
import hashlib
import http.client
import json
import os
from pathlib import Path
import platform
import re
import socket
import subprocess
import tarfile
import tempfile
import time
from urllib.request import Request, urlopen
import zipfile


CACHE = Path(__file__).resolve().parents[1] / ".engine"
HOST, PORT = "127.0.0.1", 18089
RELEASE = "b13678"
# https://github.com/ggml-org/llama.cpp/releases/expanded_assets/b13678
PACKAGES = {
    "Linux": ("ubuntu-x64.tar.gz", 24821060,
              "8b2d4ac1c4d03bf7b31e847bc091919c155cc63f5ec5f1d0d744651b6c680316"),
    "Windows": ("win-cpu-x64.zip", 27768623,
                "54a63d12104ac940440d5c662f6a0f10ff42fa2b06ec927a46fa49b5372669aa"),
}
# registry.ollama.ai/v2/library/qwen3/manifests/4b-instruct-2507-q4_K_M
MODEL_HASH = "85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9"
MODEL_URL = "https://registry.ollama.ai/v2/library/qwen3/blobs/sha256:" + MODEL_HASH
MODEL_NAME = "qwen3-4b-instruct.gguf"
MODEL_SIZE = 2497280480


def _download(url: str, filename: str, size: int, digest: str) -> Path:
    """Validate the cache too. Never publish a partially downloaded file."""
    target = CACHE / filename
    if target.is_file() and not target.is_symlink() and target.stat().st_size == size:
        with target.open("rb") as local:
            if hashlib.file_digest(local, "sha256").hexdigest() == digest:
                return target
    print(f"下载并校验 {filename}（{size / 1e6:.1f} MB）", flush=True)
    request = Request(url, headers={"User-Agent": "ai-daily-site-builder/1.0"})
    for attempt in range(2):
        try:
            with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
                partial = Path(tmp) / "download.part"
                hashed = hashlib.sha256()
                with urlopen(request, timeout=120) as response, partial.open("xb") as out:
                    if response.status != 200 or not response.geturl().startswith("https://"):
                        raise OSError("下载地址或响应异常")
                    while chunk := response.read(1024 * 1024):
                        if out.tell() + len(chunk) > size:
                            raise OSError("资源大小与记录不符")
                        hashed.update(chunk)
                        out.write(chunk)
                if partial.stat().st_size != size or hashed.hexdigest() != digest:
                    raise OSError(f"{filename} 大小或 SHA256 校验失败")
                partial.replace(target)
                return target
        except (OSError, http.client.HTTPException) as exc:
            if attempt:
                raise RuntimeError(f"下载或校验 {filename} 失败") from exc
            time.sleep(3)
    raise AssertionError("unreachable")


def _unpack(package: Path, dest: Path) -> Path:
    """Only read verified packages into a new, private directory."""
    if package.suffix == ".zip":
        with zipfile.ZipFile(package) as archive:
            for item in archive.infolist():
                if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", item.filename):
                    raise ValueError("Windows 运行包文件名异常")
                if item.filename.endswith(".dll") or item.filename == "llama-server.exe":
                    (dest / item.filename).write_bytes(archive.read(item))
        return dest / "llama-server.exe"
    # The official Linux tarball relies on relative lib*.so.* symlinks.
    with tarfile.open(package, "r:gz") as archive:
        archive.extractall(dest, filter="data")
    return dest / f"llama-{RELEASE}" / "llama-server"


def _ready() -> bool:
    connection = http.client.HTTPConnection(HOST, PORT, timeout=2)
    try:
        connection.request("GET", "/health")
        response = connection.getresponse()
        return response.status == 200 and json.loads(response.read(2048)).get("status") == "ok"
    except (OSError, http.client.HTTPException, ValueError):
        return False
    finally:
        connection.close()


def start_engine() -> subprocess.Popen:
    """Start one CPU inference slot. Caller should terminate and wait in finally."""
    system = platform.system()
    if system not in PACKAGES or platform.machine().lower() not in {"amd64", "x86_64"}:
        raise RuntimeError("自动安装引擎仅支持 Linux 或 Windows x64")
    CACHE.mkdir(parents=True, exist_ok=True)
    suffix, size, digest = PACKAGES[system]
    name = f"llama-{RELEASE}-bin-{suffix}"
    url = f"https://github.com/ggml-org/llama.cpp/releases/download/{RELEASE}/{name}"
    package = _download(url, name, size, digest)
    model = _download(MODEL_URL, MODEL_NAME, MODEL_SIZE, MODEL_HASH)
    # Refuse to send data to an unrelated service already listening on this port.
    with socket.socket() as probe:
        probe.bind((HOST, PORT))
    tmp = tempfile.TemporaryDirectory(prefix="runtime-", dir=CACHE)
    atexit.register(tmp.cleanup)
    binary = _unpack(package, Path(tmp.name))
    env = {k: v for k, v in os.environ.items()
           if k.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "HOME", "LANG"}}
    if system == "Linux":
        env["LD_LIBRARY_PATH"] = str(binary.parent)
    args = [str(binary), "--host", HOST, "--port", str(PORT), "-m", str(model),
            "-a", "qwen3-4b", "-t", "4", "-tb", "4", "-np", "1", "-c", "16384",
            "-ngl", "0", "--chat-template", "chatml", "--no-ui", "--no-agent",
            "--cors-origins", "localhost", "--no-slots"]
    with (CACHE / "server.log").open("wb") as log:
        proc = subprocess.Popen(args, cwd=binary.parent, env=env, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def stop():
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()

    atexit.register(stop)
    until = time.monotonic() + 180
    try:
        while time.monotonic() < until:
            if proc.poll() is not None:
                raise RuntimeError("模型引擎已退出，请检查 .engine/server.log")
            if _ready() and proc.poll() is None:
                return proc
            time.sleep(1)
        raise TimeoutError("等待本地模型加载超时，请检查 .engine/server.log")
    except BaseException:
        stop()
        raise
