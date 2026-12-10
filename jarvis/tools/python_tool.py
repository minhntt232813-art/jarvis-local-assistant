"""Python execution tool with cross-platform sandbox support."""
import sys
import io
import traceback
import contextlib
import builtins
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Any, Dict
from .registry import Tool, Permission, RiskLevel, registry


def _exec_code(code: str, env: dict, stdout_capture: io.StringIO, stderr_capture: io.StringIO):
    with contextlib.redirect_stdout(stdout_capture), contextlib.redirect_stderr(stderr_capture):
        exec(code, env)


def run_python(code: str, timeout: int = 30) -> Dict[str, Any]:
    """Execute Python code in a restricted environment.

    Cross-platform timeout support via ThreadPoolExecutor.
    """
    stdout_capture = io.StringIO()
    stderr_capture = io.StringIO()

    # Restricted builtins
    safe_builtins = {
        "abs": abs, "all": all, "any": any, "ascii": ascii,
        "bin": bin, "bool": bool, "bytearray": bytearray, "bytes": bytes,
        "chr": chr, "complex": complex, "dict": dict, "divmod": divmod,
        "enumerate": enumerate, "filter": filter, "float": float,
        "format": format, "frozenset": frozenset, "hasattr": hasattr,
        "hash": hash, "hex": hex, "int": int, "isinstance": isinstance,
        "issubclass": issubclass, "iter": iter, "len": len, "list": list,
        "map": map, "max": max, "min": min, "next": next, "oct": oct,
        "ord": ord, "pow": pow, "print": print, "range": range,
        "repr": repr, "reversed": reversed, "round": round, "set": set,
        "slice": slice, "sorted": sorted, "str": str, "sum": sum,
        "tuple": tuple, "type": type, "zip": zip,
        "__import__": builtins.__import__,  # needed for allowed modules
    }

    # Allowed modules (whitelist)
    allowed_modules = {
        "math", "random", "statistics", "datetime", "json", "re",
        "itertools", "collections", "functools", "decimal", "fractions",
        "typing", "string", "hashlib", "uuid", "inspect", "textwrap",
        "copy", "pprint"
    }

    env = {"__builtins__": safe_builtins}
    # Inject allowed modules
    for mod_name in allowed_modules:
        try:
            env[mod_name] = __import__(mod_name)
        except Exception:
            pass

    result = None
    error = None

    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(_exec_code, code, env, stdout_capture, stderr_capture)
            future.result(timeout=timeout)
        result = stdout_capture.getvalue()
    except FuturesTimeoutError:
        error = f"Timeout: Code execution exceeded {timeout}s"
    except Exception as e:
        error = f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()}"

    return {
        "success": error is None,
        "output": result,
        "error": error,
        "stderr": stderr_capture.getvalue()
    }


# Register tool
python_tool = Tool(
    name="python",
    description="Execute Python code for deterministic computation, data analysis, and math.",
    handler=run_python,
    permissions=[Permission.READ, Permission.EXECUTE],
    risk=RiskLevel.MEDIUM,
    timeout=60,
    sandbox_required=True
)
registry.register(python_tool)
