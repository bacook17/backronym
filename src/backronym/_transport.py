"""Send one approved OpenRouter completion without redirects or automatic retries."""

from contextlib import closing
from http.client import HTTPException, HTTPSConnection
import json
import os

from .review import _unique_keys
from .types import HostedError


MAX_REQUEST_BYTES = 32_000
_MAX_REPLY_BYTES = 262_144
_TIMEOUT_SECONDS = 120
_MESSAGES = {
    400: "OpenRouter declined the request format. Try another model.",
    401: "OpenRouter authentication failed. Check OPENROUTER_API_KEY.",
    402: "Check your OpenRouter credit balance and key spending limit.",
    403: "OpenRouter denied access. Check model and privacy permissions.",
    404: "No matching provider is available. Try another model.",
    408: "The OpenRouter request timed out.",
    413: "Shorten the project description.",
    429: "OpenRouter is rate limiting requests. Wait before trying again.",
    502: "The model provider returned an error.",
    503: "No provider is available for these settings.",
}


def _provider_error(code: object) -> HostedError:
    message = _MESSAGES.get(code) if type(code) is int else None
    return HostedError(message or "OpenRouter could not complete this request.")


def reject_key_echo(reply: dict, key: str | None = None) -> None:
    """Check each decoded layer before it can become output or the next prompt."""
    if key is None:
        key = os.environ.get("OPENROUTER_API_KEY", "")
    if key and json.dumps(key, ensure_ascii=False)[1:-1] in json.dumps(reply, ensure_ascii=False):
        raise HostedError("OpenRouter sent an unreadable response.")


def post_completion(body: bytes) -> dict:
    """Send the previewed bytes once and return the outer response object."""
    if not isinstance(body, bytes) or not 0 < len(body) <= MAX_REQUEST_BYTES:
        raise HostedError("Provide a nonempty request of at most 32,000 bytes.")
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if not key or not key.isascii() or not key.isprintable() or " " in key:
        raise HostedError("Set a valid OPENROUTER_API_KEY in your local environment.")

    try:
        # Direct, certificate-verified HTTPS. Never follow a Location header or
        # pass this credential through a process-wide URL opener.
        with closing(HTTPSConnection("openrouter.ai", timeout=_TIMEOUT_SECONDS)) as conn:
            conn.set_debuglevel(0)
            conn.request("POST", "/api/v1/chat/completions", body=body, headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + key,
            })
            with closing(conn.getresponse()) as response:
                if response.status != 200:
                    raise _provider_error(response.status)
                raw = response.read(_MAX_REPLY_BYTES + 1)
                if len(raw) > _MAX_REPLY_BYTES:
                    raise HostedError("OpenRouter's reply exceeded the size limit.")
                if response.length:
                    raise HostedError("OpenRouter returned an incomplete response.")
    except TimeoutError:
        raise HostedError("OpenRouter timed out. Check your activity before retrying.") from None
    except (OSError, HTTPException, ValueError):
        raise HostedError("Could not reach OpenRouter. Check your activity before retrying.") from None

    try:
        reply = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_keys)
        if not isinstance(reply, dict):
            raise ValueError
        if "error" in reply:
            error = reply["error"]
            raise _provider_error(error.get("code") if isinstance(error, dict) else None)
        reject_key_echo(reply, key)
    except (ValueError, RecursionError):
        raise HostedError("OpenRouter sent an unreadable response.") from None
    return reply
