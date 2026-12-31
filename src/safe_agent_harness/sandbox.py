"""P6 sandboxed code execution."""

from __future__ import annotations

import contextlib
import os
import subprocess
import sys
import tempfile
import uuid

from .core import TransientError, current_env


def run_in_sandbox(code: str, *, timeout: int = 10, use_docker: bool = True,
                   image: str = "python:3.12-slim", memory: str = "256m",
                   cpus: str = "0.5", max_output: int = 2000) -> str:
    """Run Python code in an isolated container and return stdout.

    use_docker=False runs a local isolated subprocess. That is for development
    only and is NOT a security boundary.
    """
    if not use_docker and current_env() == "production":
        raise RuntimeError("use_docker=False is not a security boundary and cannot be used "
                           "in production")
    with tempfile.TemporaryDirectory() as tmp:
        script = os.path.join(tmp, "main.py")
        with open(script, "w") as f:
            f.write(code)
        name = f"sandbox-{uuid.uuid4().hex[:12]}"
        if use_docker:
            cmd = ["docker", "run", "--rm", f"--name={name}", "--network=none", "--read-only",
                   f"--memory={memory}", f"--cpus={cpus}", "--pids-limit=64",
                   "--cap-drop=ALL", "--security-opt=no-new-privileges",
                   "-v", f"{tmp}:/work:ro", image, "python", "/work/main.py"]
        else:
            cmd = [sys.executable, "-I", script]
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=tmp)
        except subprocess.TimeoutExpired as e:
            if use_docker:                  # stopping the docker command leaves the container running
                with contextlib.suppress(OSError, subprocess.SubprocessError):
                    subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=30, check=False)
            raise TransientError(f"sandbox timed out after {timeout}s") from e
        if out.returncode != 0:
            return f"ERROR: {out.stderr.strip()[-500:]}"
        return out.stdout.strip()[-max_output:]
