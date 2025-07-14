"""Simple OpenQM socket wrapper.
Currently uses telnetlib for the standard QM TCP client protocol (same as QMClient).
The protocol is line-oriented: send a command terminated by \r, receive response
terminated by \r\nQB> prompt.
This module hides connection setup/teardown and provides send_cmd()."""

from __future__ import annotations
import telnetlib
import json
import logging
from pathlib import Path
from typing import Optional

CONFIG_PATH = Path(__file__).with_suffix("").parent / "qm_config.json"
logger = logging.getLogger("qm_connection")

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
        data = json.loads(cfg_path.read_text())
        return cls(
            host=data["host"],
            port=data["port"],
            account=data["account"],
            username=data["username"],
            password=data["password"],
            timeout=data.get("connect_timeout", 10),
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
