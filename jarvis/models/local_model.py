"""Local Model wrapper.

Two backends (config `models.local.backend`):
- "server"    (default): llama.cpp `llama-server` over its OpenAI-compatible HTTP API.
                         Jarvis starts the server itself if it is not already running.
                         Needed for newer architectures (e.g. Qwen3.5) that the
                         prebuilt llama-cpp-python wheels cannot load.
- "llama_cpp": in-process llama-cpp-python.

Falls back to a mock response if no backend can be loaded.
"""
import atexit
import importlib.util
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, Iterator, List, Optional

PROJECT_ROOT = Path(__file__).parent.parent.parent


def _add_cuda_dlls_to_path():
    """Put the pip-installed NVIDIA CUDA runtime/cuBLAS DLLs on PATH (Windows).

    The CUDA build of llama-cpp-python needs cudart64_12.dll, cublas64_12.dll and
    cublasLt64_12.dll. They come from the nvidia-cuda-runtime-cu12 and
    nvidia-cublas-cu12 packages; llama-cpp loads DLLs via PATH, not add_dll_directory.
    """
    if os.name != "nt":
        return
    for module in ("nvidia.cuda_runtime", "nvidia.cublas"):
        try:
            spec = importlib.util.find_spec(module)
        except ModuleNotFoundError:
            spec = None
        if spec and spec.submodule_search_locations:
            bin_dir = os.path.join(list(spec.submodule_search_locations)[0], "bin")
            if os.path.isdir(bin_dir) and bin_dir not in os.environ.get("PATH", ""):
                os.environ["PATH"] = bin_dir + os.pathsep + os.environ.get("PATH", "")


class LocalModel:
    """Wrapper for local GGUF models."""

    DEFAULT_STOP = ["<|im_end|>", "<|endoftext|>", "<|im_start|>"]

    def __init__(self, model_path: Optional[str] = None, n_ctx: int = 8192,
                 n_threads: Optional[int] = None, n_gpu_layers: int = -1):
        from jarvis.core.config import config
        if model_path is None:
            model_path = config.get("models.local.default", "models/local/model-Q4_K_M.gguf")
        self.model_path = Path(model_path)
        self.n_ctx = config.get("models.local.context_size", n_ctx)
        self.n_threads = n_threads or config.get("models.local.n_threads") or (os.cpu_count() or 4)
        self.n_gpu_layers = config.get("models.local.n_gpu_layers", n_gpu_layers)
        self.backend = config.get("models.local.backend", "server")
        self.server_url = str(config.get("models.local.server_url", "http://127.0.0.1:8080")).rstrip("/")
        self.server_exe = config.get("models.local.server_exe")
        self.enable_thinking = bool(config.get("models.local.enable_thinking", False))
        self._llm = None             # in-process llama_cpp.Llama (backend "llama_cpp")
        self._server_ready = False   # llama-server reachable (backend "server")
        self._server_proc: Optional[subprocess.Popen] = None
        self._load()

    @property
    def is_loaded(self) -> bool:
        return self._server_ready or self._llm is not None

    # ── Loading ────────────────────────────────────────────────────
    def _resolve_model_path(self) -> bool:
        if self.model_path.exists():
            return True
        alt = PROJECT_ROOT / "models" / "local" / self.model_path.name
        if alt.exists():
            self.model_path = alt
            return True
        return False

    def _load(self):
        if self.backend == "server":
            self._start_server_if_needed()
            return
        if not self._resolve_model_path():
            print(f"[LocalModel] WARNING: Model not found at {self.model_path}")
            return
        try:
            _add_cuda_dlls_to_path()
            from llama_cpp import Llama
            print(f"[LocalModel] Loading {self.model_path.name} (n_gpu_layers={self.n_gpu_layers}) ...")
            self._llm = Llama(
                model_path=str(self.model_path),
                n_ctx=self.n_ctx,
                n_threads=self.n_threads,
                n_gpu_layers=self.n_gpu_layers,
                verbose=False
            )
            print("[LocalModel] Loaded successfully.")
        except Exception as e:
            print(f"[LocalModel] Failed to load llama-cpp: {e}")
            self._llm = None

    def _server_healthy(self) -> bool:
        try:
            with urllib.request.urlopen(self.server_url + "/health", timeout=2) as r:
                return r.status == 200
        except (urllib.error.URLError, OSError):
            return False

    def _start_server_if_needed(self, wait_seconds: int = 180):
        if self._server_healthy():
            print(f"[LocalModel] Using running llama-server at {self.server_url}")
            self._server_ready = True
            return
        exe = Path(self.server_exe) if self.server_exe else None
        if not exe or not exe.exists():
            print(f"[LocalModel] WARNING: llama-server not found at {self.server_exe}")
            return
        if not self._resolve_model_path():
            print(f"[LocalModel] WARNING: Model not found at {self.model_path}")
            return

        port = self.server_url.rsplit(":", 1)[-1]
        ngl = 99 if int(self.n_gpu_layers) < 0 else int(self.n_gpu_layers)
        cmd = [
            str(exe), "-m", str(self.model_path),
            "-ngl", str(ngl), "-c", str(self.n_ctx), "-np", "1",
            "--host", "127.0.0.1", "--port", port, "--jinja",
            "--chat-template-kwargs", json.dumps({"enable_thinking": self.enable_thinking}),
        ]
        log_dir = PROJECT_ROOT / "logs"
        log_dir.mkdir(exist_ok=True)
        log_file = open(log_dir / "llama-server.log", "w", encoding="utf-8", errors="replace")
        print(f"[LocalModel] Starting llama-server with {self.model_path.name} (n_gpu_layers={ngl}) ...")
        self._server_proc = subprocess.Popen(
            cmd, cwd=str(exe.parent), stdout=log_file, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        atexit.register(self._stop_server)

        deadline = time.time() + wait_seconds
        while time.time() < deadline:
            if self._server_proc.poll() is not None:
                print(f"[LocalModel] llama-server exited early (code {self._server_proc.returncode}); see logs/llama-server.log")
                return
            if self._server_healthy():
                self._server_ready = True
                print("[LocalModel] llama-server ready.")
                return
            time.sleep(1)
        print("[LocalModel] llama-server did not become ready in time; see logs/llama-server.log")

    def _stop_server(self):
        if self._server_proc and self._server_proc.poll() is None:
            self._server_proc.terminate()

    # ── HTTP helpers (backend "server") ────────────────────────────
    def _request_body(self, messages, max_tokens, temperature, stop=None, stream=False) -> bytes:
        body = {
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": stream,
            "chat_template_kwargs": {"enable_thinking": self.enable_thinking},
        }
        if stop:
            body["stop"] = stop
        return json.dumps(body).encode("utf-8")

    def _post(self, body: bytes, timeout: int = 600):
        req = urllib.request.Request(
            self.server_url + "/v1/chat/completions", data=body,
            headers={"Content-Type": "application/json"},
        )
        return urllib.request.urlopen(req, timeout=timeout)

    # ── Public API ─────────────────────────────────────────────────
    def generate(self, prompt: str, max_tokens: int = 512, temperature: float = 0.3,
                 stop: Optional[List[str]] = None) -> str:
        if not self.is_loaded:
            return f"[MOCK LOCAL MODEL] Prompt received ({len(prompt)} chars). Model not loaded."
        stop_tokens = list(set((stop or []) + self.DEFAULT_STOP))
        if self._server_ready:
            # Instruct models answer plain-text prompts best through the chat template.
            return self._server_chat([{"role": "user", "content": prompt}],
                                     max_tokens, temperature, stop_tokens, "[LocalModel Error]")
        try:
            output = self._llm(prompt, max_tokens=max_tokens, temperature=temperature, stop=stop_tokens)
            return output["choices"][0]["text"].strip()
        except Exception as e:
            return f"[LocalModel Error] {e}"

    def chat(self, messages: List[Dict[str, str]], max_tokens: int = 512,
             temperature: float = 0.7) -> str:
        """Chat-format inference for models supporting chat templates."""
        if not self.is_loaded:
            return "[MOCK LOCAL MODEL] Chat mode not available."
        if self._server_ready:
            return self._server_chat(messages, max_tokens, temperature, None, "[LocalModel Chat Error]")
        try:
            output = self._llm.create_chat_completion(
                messages=messages, max_tokens=max_tokens, temperature=temperature)
            return output["choices"][0]["message"]["content"].strip()
        except Exception as e:
            return f"[LocalModel Chat Error] {e}"

    def stream_chat(self, messages: List[Dict[str, str]], max_tokens: int = 1024,
                    temperature: float = 0.7) -> Iterator[str]:
        """Yield the growing response text as tokens arrive."""
        if not self.is_loaded:
            yield "[MOCK LOCAL MODEL] Chat mode not available."
            return
        if self._llm is not None:
            partial = ""
            for chunk in self._llm.create_chat_completion(
                    messages=messages, max_tokens=max_tokens, temperature=temperature, stream=True):
                token = chunk["choices"][0].get("delta", {}).get("content", "")
                if token:
                    partial += token
                    yield partial
            return
        partial = ""
        try:
            with self._post(self._request_body(messages, max_tokens, temperature, stream=True)) as r:
                for raw in r:
                    line = raw.decode("utf-8", errors="replace").strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    delta = json.loads(data)["choices"][0].get("delta", {})
                    token = delta.get("content") or ""
                    if token:
                        partial += token
                        yield partial
        except Exception as e:
            yield partial + f"\n\n[LocalModel Error] {e}"

    def _server_chat(self, messages, max_tokens, temperature, stop, err_prefix) -> str:
        try:
            with self._post(self._request_body(messages, max_tokens, temperature, stop)) as r:
                out = json.loads(r.read().decode("utf-8"))
            return (out["choices"][0]["message"].get("content") or "").strip()
        except Exception as e:
            return f"{err_prefix} {e}"
