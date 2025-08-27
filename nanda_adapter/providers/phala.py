# nanda_adapter/providers/phala.py
import json
import os
import re
import shlex
import subprocess
from pathlib import Path
from urllib.parse import urlparse

from .base import Provider


class PhalaProvider(Provider):
    """
    Optional Phala Cloud backend using the Phala CLI.
    - Logs in (non-interactive if PHALA_API_KEY is present)
    - Creates a CVM from docker-compose-phala.yml
    - Parses JSON output to extract app_id & endpoint
    - Writes an env file (.env.phala) with:
        DSTACK_APP_ID, DSTACK_GATEWAY, PHALA_AGENT_PORT, PHALA_API_PORT
    - Returns metadata via enroll_info()
    """

    def __init__(self):
        self._app = None
        self._env_file_out = None

    # ---------- Public API ----------

    def start(self, **kwargs) -> None:
        """
        Expected kwargs (most are optional; sensible defaults provided):
          - compose_path: str (default: 'docker-compose-phala.yml')
          - base_env_file: str | None (your base .env to merge at deploy time)
          - env_file_out: str (default: '.env.phala')
          - name: str (CVM name; default: 'nanda')
          - phala_bin: str (path to 'phala' binary; defaults to autodetect)
          - anthropic_key / domain: optional (not used by CLI, kept for symmetry)
          - agent_port: int (default: 6000)
          - api_port: int (default: 6001)
          - api_key: str (default: env PHALA_API_KEY if present)
        """
        compose_path = kwargs.get("compose_path", "docker-compose-phala.yml")
        base_env_file = kwargs.get("base_env_file")  # may be None
        self._env_file_out = kwargs.get("env_file_out", ".env.phala")
        name = kwargs.get("name", "nanda")
        phala_bin = kwargs.get("phala_bin")  # may be None
        agent_port = int(kwargs.get("agent_port", 6000))
        api_port = int(kwargs.get("api_port", 6001))

        # Login
        api_key = kwargs.get("api_key") or os.getenv("PHALA_API_KEY")
        self._ensure_login(api_key=api_key, phala_bin=phala_bin)

        # Create CVM from compose
        app = self._create_cvm(
            name=name,
            compose_path=compose_path,
            base_env_file=base_env_file,
            phala_bin=phala_bin,
        )

        # Ensure we have app_id + endpoint
        app_id = app.get("app_id") or app.get("appId")
        endpoint = app.get("endpoint") or app.get("url") or app.get("publicUrl")

        if not app_id or not endpoint:
            # Try fetching details if initial create output was sparse
            if app_id:
                details = self._cvms_get(app_id, phala_bin=phala_bin)
                endpoint = endpoint or details.get("endpoint")
            else:
                raise RuntimeError(
                    "Phala CVM create did not return an app_id or endpoint. "
                    "Please check CLI output and versions."
                )

        # Derive gateway host from endpoint
        dstack_gateway = self._extract_gateway_from_endpoint(endpoint)
        # Write .env.phala for docker compose interpolation
        self._write_env_phala(
            path=self._env_file_out,
            app_id=app_id,
            gateway=dstack_gateway,
            agent_port=agent_port,
            api_port=api_port,
        )

        # Save metadata for enroll_info()
        self._app = {
            "app_id": app_id,
            "endpoint": endpoint,
            "gateway": dstack_gateway,
            "env_file": str(self._env_file_out),
            "agent_port": agent_port,
            "api_port": api_port,
        }

    def enroll_info(self) -> dict:
        return {"backend": "phala", **(self._app or {})}

    # ---------- Helpers ----------

    def _detect_phala_cmd(self, phala_bin: str | None) -> list[str]:
        """
        Return the command prefix to run Phala CLI:
          - If phala_bin provided, use it.
          - Else try 'phala'; if missing, fall back to 'npx phala'.
        """
        if phala_bin:
            return [phala_bin]

        # Try plain 'phala'
        if self._which("phala"):
            return ["phala"]

        # Fallback to npx
        return ["npx", "phala"]

    def _which(self, exe: str) -> bool:
        """Simple PATH checker."""
        for p in os.environ.get("PATH", "").split(os.pathsep):
            candidate = Path(p) / exe
            if candidate.exists() and os.access(candidate, os.X_OK):
                return True
        return False

    def _run_cli(self, args: list[str], phala_bin: str | None) -> str:
        """
        Run a Phala CLI command and return stdout (text).
        Raises CalledProcessError on failure with helpful message.
        """
        cmd = self._detect_phala_cmd(phala_bin) + args
        try:
            return subprocess.check_output(cmd, text=True)
        except FileNotFoundError:
            raise RuntimeError(
                "Phala CLI not found. Install it or set PHALA_BIN to the binary path. "
                "Fallback requires Node: 'npm i -g @phala/factory' or use 'npx phala'."
            )
        except subprocess.CalledProcessError as e:
            raise RuntimeError(
                f"Phala CLI failed:\n  CMD: {shlex.join(cmd)}\n  OUT: {e.stdout}\n  ERR: {e.stderr}"
            )

    def _ensure_login(self, api_key: str | None, phala_bin: str | None) -> None:
        """
        Login non-interactively when API key is provided; otherwise attempt
        interactive login (the CLI may open a browser or prompt).
        """
        if api_key:
            self._run_cli(["auth", "login", "--api-key", api_key], phala_bin)
        else:
            # Will prompt if needed
            self._run_cli(["auth", "login"], phala_bin)

    def _create_cvm(
        self,
        name: str,
        compose_path: str,
        base_env_file: str | None,
        phala_bin: str | None,
    ) -> dict:
        """
        Create a CVM from docker-compose and return parsed JSON.
        We prefer JSON output for robustness.
        """
        args = ["cvms", "create", "--name", name, "-m", "docker-compose", "-c", compose_path, "-j"]
        if base_env_file:
            args += ["--env-file", base_env_file]

        out = self._run_cli(args, phala_bin)
        try:
            return json.loads(out)
        except json.JSONDecodeError:
            # If CLI prints warnings + JSON, try last JSON block
            last_json = self._extract_last_json_block(out)
            if last_json:
                return json.loads(last_json)
            raise RuntimeError(f"Unexpected Phala CLI output (not JSON):\n{out}")

    def _cvms_get(self, app_id: str, phala_bin: str | None) -> dict:
        out = self._run_cli(["cvms", "get", app_id, "-j"], phala_bin)
        try:
            return json.loads(out)
        except json.JSONDecodeError:
            last_json = self._extract_last_json_block(out)
            if last_json:
                return json.loads(last_json)
            return {}

    def _extract_last_json_block(self, text: str) -> str | None:
        """
        Best-effort: find the last {...} block for cases where the CLI logs text then JSON.
        """
        candidates = list(re.finditer(r"{.*}", text, flags=re.DOTALL))
        if not candidates:
            return None
        return candidates[-1].group(0)

    def _extract_gateway_from_endpoint(self, endpoint: str) -> str:
        """
        endpoint looks like: https://<APPID>-<PORT>.<GATEWAY>/...
        We need GATEWAY (right side of the first dot).
        """
        host = urlparse(endpoint).netloc  # <APPID>-<PORT>.<GATEWAY>
        parts = host.split(".", 1)
        if len(parts) < 2:
            # As a fallback, return the full host (compose can still use DSTACK_ENDPOINT directly)
            return host
        return parts[1]

    def _write_env_phala(
        self,
        path: str | os.PathLike,
        app_id: str,
        gateway: str,
        agent_port: int,
        api_port: int,
    ) -> None:
        """
        Write an env file with DSTACK_* and PHALA_* vars that your compose
        can interpolate:
          DSTACK_APP_ID
          DSTACK_GATEWAY
          PHALA_AGENT_PORT
          PHALA_API_PORT
        """
        content = (
            f"DSTACK_APP_ID={app_id}\n"
            f"DSTACK_GATEWAY={gateway}\n"
            f"PHALA_AGENT_PORT={agent_port}\n"
            f"PHALA_API_PORT={api_port}\n"
        )
        Path(path).write_text(content, encoding="utf-8")
