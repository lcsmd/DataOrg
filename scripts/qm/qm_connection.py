"""Simple OpenQM socket wrapper.
Currently uses telnetlib for the standard QM TCP client protocol (same as QMClient).
The protocol is line-oriented: send a command terminated by \r, receive response
terminated by \r\nQB> prompt.
This module hides connection setup/teardown and provides send_cmd()."""

from __future__ import annotations
try:
    import telnetlib  # stdlib on CPython <=3.11
except ModuleNotFoundError:
    import telnetlib3 as telnetlib  # fallback for Py>=3.12
import json
import os
import logging
from pathlib import Path
from typing import Optional

CONFIG_PATH = Path(__file__).with_suffix("").parent / "qm_config.json"
logger = logging.getLogger("qm_connection")

# Attempt to load environment variables from an optional env.txt/.env file in the same
# directory. This lets users store sensitive credentials outside of version control.
try:
    from dotenv import load_dotenv  # type: ignore

    # Look for either .env or env.txt next to this module
    for _fname in (".env", "env.txt"):
        _env_path = Path(__file__).with_suffix("").parent / _fname
        if _env_path.exists():
            load_dotenv(_env_path)  # do not override explicit env_vars
            break
except ImportError:
    # python-dotenv not installed – simple fallback: load KEY=VALUE lines ourselves
    for _fname in (".env", "env.txt"):
        _env_path = Path(__file__).with_suffix("").parent / _fname
        if _env_path.exists():
            for _line in _env_path.read_text().splitlines():
                if _line.strip() and not _line.strip().startswith("#") and "=" in _line:
                    k, v = _line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())
            break

class QMConnection:
    """Context-manager wrapper around a QM telnet session."""

    def __init__(self, host: str, port: int, account: str, username: str, password: str,
                 timeout: int = 10):
        self.host = host
        self.port = port
        self.account = account
        self.username = username
        self.password = password
        self.timeout = timeout
        self.tn: Optional[telnetlib.Telnet] = None

    @classmethod
    def from_config(cls, cfg_path: Path = CONFIG_PATH):
        # Load baseline settings from JSON file
        data = json.loads(cfg_path.read_text())

        # Environment variables override JSON – this lets users keep secrets
        host = os.getenv("QM_HOST", data["host"])
        port = int(os.getenv("QM_PORT", data["port"]))
        account = os.getenv("QM_ACCOUNT", data["account"])
        username = os.getenv("QM_USERNAME", data["username"])
        password = os.getenv("QM_PASSWORD", data["password"])
        timeout = int(os.getenv("QM_CONNECT_TIMEOUT", data.get("connect_timeout", 10)))

        return cls(
            host=host,
            port=port,
            account=account,
            username=username,
            password=password,
            timeout=timeout,
        )

    # ---------- connection helpers ----------
    def __enter__(self):
        logger.debug("Connecting to QM %s:%s", self.host, self.port)
        self.tn = telnetlib.Telnet(self.host, self.port, self.timeout)
        self._login()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.tn is not None:
            try:
                self.send_cmd("LOGOFF")
            except Exception:  # noqa
                pass
            self.tn.close()

    def _login(self):
        # Expect initial banner
        self.tn.read_until(b"User:")
        self.tn.write(self.username.encode() + b"\r")
        self.tn.read_until(b"Password:")
        self.tn.write(self.password.encode() + b"\r")
        # Select account
        self.tn.read_until(b"Account:")
        self.tn.write(self.account.encode() + b"\r")
        # Wait for QB> prompt
        self.tn.read_until(b"QB>")
        logger.debug("Logged in to QM")

    def send_cmd(self, command: str) -> str:
        """Send a command and return the raw response string (without prompt)."""
        assert self.tn is not None, "Connection not open"
        self.tn.write(command.encode() + b"\r")
        resp = self.tn.read_until(b"QB>")
        # remove trailing 'QB>' and carriage returns
        text = resp.decode(errors="ignore")
        text = text.replace("QB>", "").rstrip("\r\n")
        logger.debug("CMD %s -> %s", command, text[:120])
        return text.strip()
