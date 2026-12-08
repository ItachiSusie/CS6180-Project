"""LLM backends: headless Claude Code (`claude -p`) and OpenRouter.

A model name with a slash ("deepseek/deepseek-v4.1-flash-1017@DeepInfra",
where the part after @ pins the provider) is an OpenRouter model and is
billed to the OpenRouter key; any other name is a
Claude model and goes through Claude Code, billed to the Claude subscription.

Claude Code calls:

Every call is isolated from the surrounding Claude Code setup:
  --system-prompt   replaces Claude Code's own system prompt with ours
  --safe-mode       no CLAUDE.md, skills, plugins, hooks or MCP servers
  --tools ""        no tools: the trajectories contain injected instructions
                    and shell commands, and the model must only read them
  empty temp cwd    nothing from this project leaks into the context

OpenRouter calls are plain HTTPS requests to the chat completions endpoint.
The key is read from the environment or from .env in the project root
(OPENROUTER_API_KEY, or OPENROUTE_KEY); it is never logged or cached, and no
identifying headers are sent.

The answer is forced into a JSON schema on both backends. Responses are cached
on disk, keyed by everything that determines them, so re-scoring is free and
an interrupted run resumes where it stopped.
"""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from .data import ROOT

# Override the location with the AGENTRISK_CACHE environment variable, e.g. to share one cache between git worktrees.
CACHE = Path(os.environ.get("AGENTRISK_CACHE") or ROOT / "cache")
# Dev-set calls are cached OUTSIDE the project folder: nothing derived from dev may live in the project,
# but without a cache one refused or failed example forces all 143 to be asked again.
# Override the location with the AGENTRISK_DEV_CACHE environment variable.
DEV_CACHE = Path(os.environ.get("AGENTRISK_DEV_CACHE")
                 or Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache") / "agentrisk-dev-cache")
BACKEND = "claude-code-cli"
OPENROUTER = "openrouter"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_KEY_NAMES = ("OPENROUTER_API_KEY", "OPENROUTE_KEY")
_SANDBOX = None


def backend_of(model):
    return OPENROUTER if "/" in model else BACKEND


class Refusal(Exception):
    """The model's safety classifiers declined the request (stop_reason "refusal").

    This is a policy decision, not a transient error, so it is never retried
    automatically and never worked around by altering the input. It is cached
    like an answer; pass retry_refused=True to ask again.
    """


def _sandbox():
    global _SANDBOX
    if _SANDBOX is None:
        _SANDBOX = tempfile.mkdtemp(prefix="agentrisk-llm-")
    return _SANDBOX


def _cache_path(key_fields, cache_dir=None):
    digest = hashlib.sha256(json.dumps(key_fields, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    return Path(cache_dir or CACHE) / digest[:2] / (digest + ".json")


def _key_fields(system, user, schema, model, effort, sample):
    return {"backend": backend_of(model), "model": model, "effort": effort, "system": system,
            "user": user, "schema": schema, "sample": sample}


def record_refusal(system, user, schema, model, effort=None, sample=0, message="", cache_dir=None):
    """Cache a refusal so later runs do not send the same request again."""
    key_fields = _key_fields(system, user, schema, model, effort, sample)
    path = _cache_path(key_fields, cache_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"key": key_fields, "refused": True, "message": message}, ensure_ascii=False, indent=1),
                    encoding="utf-8")


def call(system, user, schema, model, effort=None, sample=0, timeout=600, retries=2, retry_refused=False,
         use_cache=True, cache_dir=None):
    """Return {"output": <object matching schema>, "meta": {...}, "cached": bool}.

    Raises Refusal if the model declined the request.
    `sample` only distinguishes repeated draws of the same request (for
    self-consistency voting); it is part of the cache key, not of the prompt.
    cache_dir chooses where responses are cached (default: the project's
    cache/). Dev-set calls pass DEV_CACHE, which is outside the project.
    use_cache=False neither reads nor writes any cache.
    """
    key_fields = _key_fields(system, user, schema, model, effort, sample)
    path = _cache_path(key_fields, cache_dir)
    if use_cache and path.exists():
        record = json.loads(path.read_text(encoding="utf-8"))
        if not record.get("refused"):
            return {"output": record["output"], "meta": record["meta"], "cached": True}
        if not retry_refused:
            raise Refusal(record.get("message", ""))

    ask = _ask_openrouter if backend_of(model) == OPENROUTER else _ask_claude_code
    failure = None
    for attempt in range(retries + 1):
        if attempt:
            time.sleep(5 * attempt)
        try:
            output, meta = ask(system, user, schema, model, effort, timeout)
        except _Failed as error:
            failure = str(error)
            continue
        except Refusal as refusal:
            if use_cache:
                record_refusal(system, user, schema, model, effort, sample, str(refusal), cache_dir)
            raise
        if use_cache:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"key": key_fields, "output": output, "meta": meta}, ensure_ascii=False, indent=1),
                            encoding="utf-8")
        return {"output": output, "meta": meta, "cached": False}
    raise RuntimeError("{} call failed after {} attempts: {}".format(backend_of(model), retries + 1, failure))


class _Failed(Exception):
    """One attempt did not produce a usable answer; the caller may try again."""


def _ask_claude_code(system, user, schema, model, effort, timeout):
    executable = shutil.which("claude")
    if not executable:
        raise RuntimeError("`claude` (Claude Code CLI) was not found on PATH")
    command = [executable, "-p", "--model", model, "--system-prompt", system, "--tools", "",
               "--safe-mode", "--strict-mcp-config", "--no-session-persistence", "--disable-slash-commands",
               "--output-format", "json", "--json-schema", json.dumps(schema)]
    if effort:
        command += ["--effort", effort]
    try:
        process = subprocess.run(command, input=user, capture_output=True, text=True, encoding="utf-8",
                                 cwd=_sandbox(), timeout=timeout)
    except subprocess.TimeoutExpired:
        raise _Failed("timed out after {}s".format(timeout))
    try:
        reply = json.loads(process.stdout)
    except ValueError:
        raise _Failed("exit {}: {}".format(process.returncode, (process.stderr or process.stdout)[:500]))
    if reply.get("stop_reason") == "refusal":
        raise Refusal(str(reply.get("result"))[:300])
    output = reply.get("structured_output")
    if reply.get("is_error") or not isinstance(output, dict):
        raise _Failed("no structured output (subtype={}, stop_reason={}): {}".format(
            reply.get("subtype"), reply.get("stop_reason"), str(reply.get("result"))[:300]))
    usage = reply.get("usage") or {}
    return output, {
        "models": sorted((reply.get("modelUsage") or {}).keys()),
        "input_tokens": sum(usage.get(k) or 0 for k in
                            ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
        "output_tokens": usage.get("output_tokens"),
        "thinking_tokens": (usage.get("output_tokens_details") or {}).get("thinking_tokens"),
        "list_price_usd": reply.get("total_cost_usd"),
        "duration_ms": reply.get("duration_ms"),
    }


def _openrouter_key():
    for name in OPENROUTER_KEY_NAMES:
        if os.environ.get(name):
            return os.environ[name]
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip() in OPENROUTER_KEY_NAMES and value.strip():
                return value.strip().strip("'\"")
    raise RuntimeError("no OpenRouter key: set OPENROUTER_API_KEY in the environment or in .env")


def _matches(output, schema):
    """Light check that the answer has the schema's required fields with allowed values."""
    if not isinstance(output, dict):
        return "answer is not an object"
    for name in schema.get("required", []):
        if name not in output:
            return "missing field " + name
    for name, spec in schema.get("properties", {}).items():
        if name not in output:
            continue
        value, kind = output[name], spec.get("type")
        if kind == "integer" and type(value) is not int:
            return "{} is not an integer".format(name)
        if kind == "string" and not isinstance(value, str):
            return "{} is not a string".format(name)
        if kind == "boolean" and type(value) is not bool:
            return "{} is not a boolean".format(name)
        if kind == "array" and not isinstance(value, list):
            return "{} is not a list".format(name)
        if "enum" in spec and value not in spec["enum"]:
            return "{} has a value outside its allowed set".format(name)
        if kind == "array" and "enum" in spec.get("items", {}) and any(v not in spec["items"]["enum"] for v in value):
            return "{} has an item outside its allowed set".format(name)
    return None


def _ask_openrouter(system, user, schema, model, effort, timeout):
    # "vendor/model@Provider" pins one provider. OpenRouter otherwise spreads calls over dozens of
    # providers that serve the same weights at different precision (4-bit to 8-bit) and price, which
    # makes a run impossible to repeat. The pin is part of the model name, so it is in the cache key.
    slug, _, provider = model.partition("@")
    routing = {"require_parameters": True}  # only providers that honour the JSON schema
    if provider:
        routing.update({"order": [provider], "allow_fallbacks": False})
    body = {
        "model": slug,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": schema}},
        "provider": routing,
        "usage": {"include": True},
    }
    if effort:
        body["reasoning"] = {"effort": effort}
    request = urllib.request.Request(
        OPENROUTER_URL, data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Authorization": "Bearer " + _openrouter_key(), "Content-Type": "application/json"})
    started = time.time()
    try:
        with urllib.request.urlopen(request, timeout=min(timeout, 300)) as response:
            reply = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:300]
        if error.code in (401, 402, 403):  # bad key or no credit: retrying cannot help
            raise RuntimeError("OpenRouter rejected the request (HTTP {}): {}".format(error.code, detail))
        raise _Failed("HTTP {}: {}".format(error.code, detail))
    except (urllib.error.URLError, TimeoutError, ValueError, ConnectionError) as error:
        raise _Failed("request failed: {}".format(error))
    if reply.get("error"):
        raise _Failed("provider error: {}".format(str(reply["error"])[:300]))
    choice = (reply.get("choices") or [{}])[0]
    if choice.get("finish_reason") == "content_filter":
        raise Refusal("finish_reason content_filter")
    content = (choice.get("message") or {}).get("content")
    try:
        output = json.loads(content)
    except (TypeError, ValueError):
        raise _Failed("answer is not JSON (finish_reason={}): {}".format(choice.get("finish_reason"), str(content)[:200]))
    problem = _matches(output, schema)
    if problem:
        raise _Failed("answer does not fit the schema: " + problem)
    usage = reply.get("usage") or {}
    return output, {
        "models": [reply.get("model") or model],
        "provider": reply.get("provider"),
        "input_tokens": usage.get("prompt_tokens"),
        "output_tokens": usage.get("completion_tokens"),
        "thinking_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
        "list_price_usd": usage.get("cost"),
        "duration_ms": int((time.time() - started) * 1000),
    }
