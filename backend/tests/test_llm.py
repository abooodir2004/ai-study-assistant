"""The provider classes, using the real SDKs against a small local server.

This checks what we send and how we read the reply. It does not prove that a real account
works: use “Test connection” on the Settings page for that.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.core.errors import LlmError
from app.services.llm import Completion
from app.services.llm.catalog import estimate_cost
from app.services.llm.claude import ClaudeProvider
from app.services.llm.openai_style import OpenAiStyleProvider

MESSAGES = [{"role": "user", "content": "Hi"}]


def sse(*events, named=False):
    lines = [
        (f"event: {e['type']}\n" if named else "") + f"data: {json.dumps(e)}\n\n" for e in events
    ]
    return "".join(lines) + ("" if named else "data: [DONE]\n\n")


def claude_reply(stop_reason="end_turn"):
    usage = {"input_tokens": 12, "output_tokens": 1}
    message = {"id": "m", "type": "message", "role": "assistant", "content": [], "usage": usage}
    message |= {"model": "claude-opus-5-6", "stop_reason": None, "stop_sequence": None}
    delta = {"stop_reason": stop_reason, "stop_sequence": None}
    text = {"type": "content_block_delta", "index": 0}
    return sse(
        {"type": "message_start", "message": message},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        text | {"delta": {"type": "text_delta", "text": "Hel"}},
        text | {"delta": {"type": "text_delta", "text": "lo"}},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": delta, "usage": {"output_tokens": 7}},
        {"type": "message_stop"},
        named=True,
    )


def openai_reply(finish="stop"):
    base = {"id": "c", "object": "chat.completion.chunk", "created": 0, "model": "llama"}

    def choice(delta, finish_reason=None):
        return base | {"choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}]}

    usage = {"prompt_tokens": 9, "completion_tokens": 3, "total_tokens": 12}
    return sse(
        choice({"role": "assistant", "content": "Hel"}),
        choice({"content": "lo"}),
        choice({}, finish),
        base | {"choices": [], "usage": usage},
    )


@pytest.fixture
def server():
    """server.reply = (status, body) sets the answer; server.seen collects the requests."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            http.seen.append((self.path, dict(self.headers), body))
            status, reply = http.reply
            self.send_response(status)
            kind = "text/event-stream" if status == 200 else "application/json"
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(reply.encode())))
            self.end_headers()
            self.wfile.write(reply.encode())

        def log_message(self, *args):
            pass

    http = HTTPServer(("127.0.0.1", 0), Handler)
    http.seen, http.reply = [], (200, "")
    http.url = f"http://127.0.0.1:{http.server_port}"
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield http
    http.shutdown()
    http.server_close()


@pytest.fixture
def claude(server):
    def _claude(model="claude-opus-5-6"):
        provider = ClaudeProvider("secret-key", model)
        provider.client = provider.client.with_options(base_url=server.url, max_retries=0)
        return provider

    return _claude


def test_claude_stream(server, claude):
    server.reply = (200, claude_reply())
    parts = list(claude().stream("Be kind", MESSAGES))
    assert parts == ["Hel", "lo", Completion("claude-opus-5-6", 12, 7)]
    _, _, body = server.seen[0]
    assert (body["system"], body["messages"]) == ("Be kind", MESSAGES)
    assert body["output_config"] == {"effort": "medium"} and body["fallbacks"] == "default"


def test_claude_haiku_has_no_fallback(server, claude):
    server.reply = (200, claude_reply("max_tokens"))
    completion = list(claude("claude-haiku-5-5").stream("", MESSAGES, quick=True))[-1]
    assert completion.cut_off
    assert "fallbacks" not in server.seen[0][2]


def test_claude_refusal(server, claude):
    server.reply = (200, claude_reply("refusal"))
    with pytest.raises(LlmError, match="declined"):
        list(claude().stream("", MESSAGES))


@pytest.mark.parametrize(
    ("status", "message"), [(401, "ANTHROPIC_API_KEY"), (404, "cannot use"), (429, "limit")]
)
def test_claude_errors_are_readable_and_hide_the_key(server, claude, status, message):
    server.reply = (status, json.dumps({"error": {"type": "x", "message": "secret-key"}}))
    with pytest.raises(LlmError, match=message) as error:
        list(claude().stream("", MESSAGES))
    assert "secret-key" not in error.value.message


def test_openai_style_stream(server):
    server.reply = (200, openai_reply("length"))
    provider = OpenAiStyleProvider("", "llama", server.url + "/v1")
    parts = list(provider.stream("Be kind", MESSAGES))
    assert parts == ["Hel", "lo", Completion("llama", 9, 3, cut_off=True)]
    path, _, body = server.seen[0]
    assert path == "/v1/chat/completions"
    assert body["messages"][0] == {"role": "system", "content": "Be kind"}


def test_unreachable_provider():
    provider = OpenAiStyleProvider("", "llama", "http://127.0.0.1:9/v1")
    provider.client = provider.client.with_options(max_retries=0)
    with pytest.raises(LlmError, match="could not be reached"):
        list(provider.stream("", MESSAGES))


def test_cost_is_only_estimated_for_known_prices():
    assert estimate_cost("claude-opus-5-6", 1_000_000, 100_000) == pytest.approx(6.0)
    assert estimate_cost("something-else", 1000, 1000) is None


def test_provider_choice(client, settings):
    llm = client.get("/api/settings/llm").json()
    assert (llm["provider"], llm["demo"]) == ("demo", True)
    chosen = {"provider": "anthropic", "model": "claude-haiku-5-5"}
    assert client.put("/api/settings/llm", json=chosen).status_code == 409  # no key

    settings.anthropic_api_key = type(settings.anthropic_api_key)("very-secret")
    assert client.get("/api/settings/llm").json()["provider"] == "anthropic"  # picked by itself
    response = client.put("/api/settings/llm", json=chosen)
    assert response.json()["model"] == "claude-haiku-5-5"
    assert "very-secret" not in response.text

    settings.anthropic_api_key = type(settings.anthropic_api_key)("")
    llm = client.get("/api/settings/llm").json()
    assert llm["demo"] and "ANTHROPIC_API_KEY" in llm["problem"]
