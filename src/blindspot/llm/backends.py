"""LLM backends. Both return the same LLMResult so callers never care which one ran.

claude_cli     `claude -p` on the user's Claude subscription. Runs in an empty working
               directory with no tools and no settings, so it sees only our prompt.
anthropic_api  Pay-per-token Anthropic API (official SDK). Off unless config says so.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel


class LLMError(Exception):
    """Call failed in a way a retry may fix (timeout, overload)."""


class LLMAuthError(LLMError):
    """Not signed in / token expired. Retrying won't help; the user must sign in."""


class LLMRefusal(LLMError):
    pass


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0


@dataclass
class LLMResult:
    data: dict[str, Any]
    model: str
    usage: Usage = field(default_factory=Usage)
    cost_usd: float = 0.0  # money actually spent
    notional_usd: float | None = None  # API-price equivalent
    backend: str = ""


class Backend(Protocol):
    name: str

    def complete(
        self, *, model: str, system: str, user: str, schema: type[BaseModel], max_tokens: int
    ) -> LLMResult: ...


def _clean_env() -> dict[str, str]:
    """Minimal environment so the CLI uses its own stored sign-in, not whatever the parent
    process (e.g. the Claude desktop app) injected."""
    keep = ("HOME", "USER", "LOGNAME", "LANG", "TMPDIR", "SHELL")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env["PATH"] = os.environ.get("PATH", "/usr/bin:/bin")
    # No background helper calls (they ran on another model and burned quota).
    env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] = "1"
    return env


class ClaudeCliBackend:
    name = "claude_cli"

    def __init__(
        self,
        executable: str,
        model_alias: dict[str, str],
        workdir: Path,
        timeout_seconds: int = 600,
        runner=subprocess.run,
    ):
        self.executable = shutil.which(executable) or executable
        self.model_alias = model_alias
        self.workdir = workdir
        self.timeout = timeout_seconds
        self._run = runner

    def complete(
        self,
        *,
        model: str,
        system: str,
        user: str,
        schema: type[BaseModel],
        max_tokens: int = 16000,
    ) -> LLMResult:
        self.workdir.mkdir(parents=True, exist_ok=True)
        cmd = [
            self.executable,
            "-p",
            "--model",
            self.model_alias.get(model, model),
            "--output-format",
            "json",
            "--tools",
            "",
            "--no-session-persistence",
            "--setting-sources",
            "",
            # Without these the CLI loads the user's MCP servers/plugins: ~83k tokens per call.
            "--strict-mcp-config",
            "--mcp-config",
            '{"mcpServers":{}}',
            "--disable-slash-commands",
            "--system-prompt",
            system,
            "--json-schema",
            json.dumps(schema.model_json_schema()),
        ]
        try:
            proc = self._run(
                cmd,
                input=user,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                cwd=self.workdir,
                env=_clean_env(),
            )
        except subprocess.TimeoutExpired as exc:
            raise LLMError(f"claude CLI timed out after {self.timeout}s") from exc
        try:
            out = json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            raise LLMError(
                f"claude CLI returned non-JSON (rc={proc.returncode}): "
                f"{(proc.stderr or proc.stdout)[:300]}"
            ) from exc
        if out.get("is_error"):
            msg = str(out.get("result", ""))
            if out.get("api_error_status") in (401, 403) or "authenticate" in msg.lower():
                raise LLMAuthError("Claude CLI is not signed in: run `claude auth login` once")
            raise LLMError(f"claude CLI error: {msg[:300]}")
        if out.get("stop_reason") == "refusal":
            raise LLMRefusal(str(out.get("result", ""))[:300])
        used = set((out.get("modelUsage") or {}).keys())
        if used and model not in used:
            # Aliases can resolve to an older model; never record the wrong one silently.
            raise LLMError(f"claude CLI ran {sorted(used)} instead of {model}")
        data = out.get("structured_output")
        if data is None:
            raise LLMError("claude CLI returned no structured_output")
        u = out.get("usage") or {}
        return LLMResult(
            data=data,
            model=model,
            usage=Usage(
                input_tokens=int(u.get("input_tokens") or 0),
                output_tokens=int(u.get("output_tokens") or 0),
                cache_write_tokens=int(u.get("cache_creation_input_tokens") or 0),
                cache_read_tokens=int(u.get("cache_read_input_tokens") or 0),
            ),
            cost_usd=0.0,
            notional_usd=float(out.get("total_cost_usd") or 0.0),
            backend=self.name,
        )


class AnthropicApiBackend:
    """Pay-per-token path. Only used when config llm.backend = anthropic_api."""

    name = "anthropic_api"

    def __init__(self, client=None):
        if client is None:
            import anthropic

            client = anthropic.Anthropic()
        self.client = client

    def complete(
        self,
        *,
        model: str,
        system: str,
        user: str,
        schema: type[BaseModel],
        max_tokens: int = 16000,
    ) -> LLMResult:
        resp = self.client.messages.parse(
            model=model,
            max_tokens=max_tokens,
            # Static instructions first and cached (SPEC §7).
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}],
            output_format=schema,
        )
        if resp.stop_reason == "refusal":
            raise LLMRefusal(str(resp.stop_details))
        u = resp.usage
        return LLMResult(
            data=resp.parsed_output.model_dump(mode="json"),
            model=model,
            usage=Usage(
                input_tokens=u.input_tokens or 0,
                output_tokens=u.output_tokens or 0,
                cache_write_tokens=u.cache_creation_input_tokens or 0,
                cache_read_tokens=u.cache_read_input_tokens or 0,
            ),
            backend=self.name,
        )
