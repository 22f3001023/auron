from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class SandboxResult:
    stdout: str
    stderr: str
    exit_code: int
    mode: str  # "opensandbox" | "local_subprocess"


class SandboxRunner:
    """Executes untrusted Python/shell snippets in OpenSandbox when configured,
    falling back to an isolated temporary-directory subprocess on Windows dev.
    """

    def __init__(self, endpoint: Optional[str] = None, timeout_sec: int = 30) -> None:
        self.endpoint = endpoint or os.getenv("OPENSANDBOX_ENDPOINT")
        self.timeout_sec = timeout_sec

    async def run_python(self, code: str, env: Optional[dict[str, str]] = None) -> SandboxResult:
        if self.endpoint:
            return await self._run_opensandbox(code, env=env)
        return await self._run_local_subprocess(code, env=env)

    async def _run_opensandbox(self, code: str, env: Optional[dict[str, str]] = None) -> SandboxResult:
        """Execute code via OpenSandbox SDK if installed & endpoint configured."""
        try:
            # Dynamic import so local dev without opensandbox-sdk still works cleanly
            from opensandbox import Sandbox  # type: ignore

            async with Sandbox.create(endpoint=self.endpoint) as sb:
                exec_res = await sb.commands.run(
                    f"python -c {code!r}",
                    timeout=self.timeout_sec,
                    env=env or {},
                )
                return SandboxResult(
                    stdout=getattr(exec_res, "stdout", "") or "",
                    stderr=getattr(exec_res, "stderr", "") or "",
                    exit_code=getattr(exec_res, "exit_code", 0),
                    mode="opensandbox",
                )
        except ImportError:
            # SDK not installed; fall back to isolated local subprocess
            return await self._run_local_subprocess(code, env=env)

    async def _run_local_subprocess(self, code: str, env: Optional[dict[str, str]] = None) -> SandboxResult:
        """Isolated local subprocess fallback using a clean temp working directory."""
        with tempfile.TemporaryDirectory(prefix="amber_sb_") as tmpdir:
            script_path = Path(tmpdir) / "task.py"
            script_path.write_text(code, encoding="utf-8")

            proc_env = {
                "PATH": os.environ.get("PATH", ""),
                "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
                "TEMP": tmpdir,
                "TMP": tmpdir,
            }
            if env:
                proc_env.update(env)

            proc = await asyncio.create_subprocess_exec(
                sys.executable,
                "-I",
                str(script_path),
                cwd=tmpdir,
                env=proc_env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout_b, stderr_b = await asyncio.wait_for(
                    proc.communicate(), timeout=self.timeout_sec
                )
            except asyncio.TimeoutError:
                proc.kill()
                await proc.communicate()
                return SandboxResult(
                    stdout="",
                    stderr=f"Execution timed out after {self.timeout_sec}s",
                    exit_code=-1,
                    mode="local_subprocess",
                )

            return SandboxResult(
                stdout=stdout_b.decode("utf-8", errors="replace"),
                stderr=stderr_b.decode("utf-8", errors="replace"),
                exit_code=proc.returncode or 0,
                mode="local_subprocess",
            )

