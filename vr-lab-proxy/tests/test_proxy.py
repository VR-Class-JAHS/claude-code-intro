"""
Offline tests for vr-lab-proxy: no network, no API credit, no Whisper model.

Claude is replaced by a fake, so these check the proxy's own behavior: the token check, what it sends to
Claude (tools, system prompt, prompt caching), how it reports Claude's errors, /transcribe's checks, the
question log, the WAV reader and the discovery signature.

Run from vr-lab-proxy:
    .venv\\Scripts\\python -m unittest discover -s tests -v
"""

import hashlib
import hmac
import io
import json
import os
import sys
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

# Settings must be in place before main is imported: main, questionlog and speech read them at import time.
# load_dotenv() never overrides variables that are already set, so the real .env can't switch these on.
os.environ.update({
    "ANTHROPIC_API_KEY": "test-key-not-real",
    "PROXY_TOKEN": "test-token",
    "CLAUDE_MODEL": "test-model",
    "ANNOUNCE": "0",
    "LOG_QUESTIONS": "0",
    "WHISPER": "0",
})
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import anthropic  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

try:  # anthropic 2.x ships its HTTP library as httpx2; older versions use httpx
    import httpx2 as httpx  # noqa: E402
except ImportError:
    import httpx  # noqa: E402

import discovery  # noqa: E402
import main  # noqa: E402
import questionlog  # noqa: E402
import speech  # noqa: E402

TOKEN = "test-token"
API_REQUEST = httpx.Request("POST", "https://api.anthropic.com/v1/messages")


def wav_bytes(seconds=1.0, rate=16000, channels=1, sampwidth=2, value=1000) -> bytes:
    frames = int(seconds * rate)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(sampwidth)
        w.setframerate(rate)
        if sampwidth == 2:
            w.writeframes(np.full(frames * channels, value, dtype="<i2").tobytes())
        else:
            w.writeframes(bytes([128]) * frames * channels * sampwidth)
    return buf.getvalue()


class FakeResponse:
    def __init__(self, data):
        self._data = data

    def model_dump(self):
        return self._data


class FakeMessages:
    """Stands in for client.messages: records each request and returns a canned reply or raises."""

    def __init__(self):
        self.calls = []
        self.reply = {
            "id": "msg_test", "type": "message", "role": "assistant", "model": "test-model",
            "content": [{"type": "text", "text": "Hello from the fake."}],
            "stop_reason": "end_turn", "usage": {"input_tokens": 10, "output_tokens": 5},
        }
        self.error = None

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return FakeResponse(self.reply)


class ProxyTestCase(unittest.TestCase):
    def setUp(self):
        self.fake = FakeMessages()
        self._real_messages = main.client.messages
        main.client.messages = self.fake
        self.http = TestClient(main.app)  # not used as a context manager, so no announcer or Whisper warm-up

    def tearDown(self):
        main.client.messages = self._real_messages

    def chat(self, body=None, token=TOKEN):
        body = body or {"messages": [{"role": "user", "content": "Drop a ball."}]}
        return self.http.post("/chat", json=body, headers={"X-Proxy-Token": token})


class HealthTests(ProxyTestCase):
    def test_health_reports_model_and_voice(self):
        r = self.http.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"ok": True, "model": "test-model", "voice": False})


class ChatTests(ProxyTestCase):
    def test_wrong_token_is_refused_without_calling_claude(self):
        r = self.chat(token="wrong")
        self.assertEqual(r.status_code, 401)
        self.assertEqual(self.fake.calls, [])

    def test_missing_token_is_refused(self):
        r = self.http.post("/chat", json={"messages": []})
        self.assertEqual(r.status_code, 401)
        self.assertEqual(self.fake.calls, [])

    def test_reply_comes_back_unchanged(self):
        r = self.chat()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), self.fake.reply)

    def test_sends_model_messages_and_conversation_cache(self):
        messages = [{"role": "user", "content": "Drop a ball."}]
        self.chat({"messages": messages})
        call = self.fake.calls[0]
        self.assertEqual(call["model"], "test-model")
        self.assertEqual(call["messages"], messages)
        self.assertEqual(call["max_tokens"], main.MAX_TOKENS)
        self.assertEqual(call["cache_control"], {"type": "ephemeral"})
        self.assertNotIn("tools", call)
        self.assertNotIn("system", call)

    def test_tools_and_cached_system_prompt_are_passed_on(self):
        tools = [{"name": "spawn_object", "description": "Spawn.", "input_schema": {"type": "object"}}]
        self.chat({"messages": [{"role": "user", "content": "hi"}], "tools": tools, "system": "You are a lab assistant."})
        call = self.fake.calls[0]
        self.assertEqual(call["tools"], tools)
        self.assertEqual(call["system"], [{"type": "text", "text": "You are a lab assistant.",
                                           "cache_control": {"type": "ephemeral"}}])

    def test_tool_use_round_trip_shape(self):
        """A tool_use reply passes through, and the follow-up with tool_result is forwarded as sent."""
        self.fake.reply = {
            "content": [{"type": "tool_use", "id": "toolu_1", "name": "spawn_object", "input": {"type": "ball"}}],
            "stop_reason": "tool_use",
        }
        first = self.chat().json()
        self.assertEqual(first["stop_reason"], "tool_use")
        followup = [
            {"role": "user", "content": "Drop a ball."},
            {"role": "assistant", "content": first["content"]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "Spawned."}]},
        ]
        self.chat({"messages": followup})
        self.assertEqual(self.fake.calls[1]["messages"], followup)

    def test_rate_limit_becomes_friendly_429(self):
        self.fake.error = anthropic.RateLimitError(
            "rate limited", response=httpx.Response(429, request=API_REQUEST), body=None)
        r = self.chat()
        self.assertEqual(r.status_code, 429)
        self.assertIn("busy", r.json()["detail"])

    def test_claude_error_status_and_message_pass_through(self):
        self.fake.error = anthropic.BadRequestError(
            "messages: roles must alternate", response=httpx.Response(400, request=API_REQUEST), body=None)
        r = self.chat()
        self.assertEqual(r.status_code, 400)
        self.assertIn("roles must alternate", r.json()["detail"])

    def test_cannot_reach_claude_is_502(self):
        self.fake.error = anthropic.APIConnectionError(request=API_REQUEST)
        r = self.chat()
        self.assertEqual(r.status_code, 502)
        self.assertEqual(r.json()["detail"], "could not reach Claude API")

    def test_body_without_messages_is_rejected(self):
        r = self.http.post("/chat", json={"tools": []}, headers={"X-Proxy-Token": TOKEN})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(self.fake.calls, [])


class TranscribeTests(ProxyTestCase):
    def post_wav(self, data, token=TOKEN):
        return self.http.post("/transcribe", content=data, headers={"X-Proxy-Token": token})

    def test_wrong_token_is_refused(self):
        self.assertEqual(self.post_wav(wav_bytes(), token="wrong").status_code, 401)

    def test_voice_off_is_501(self):
        r = self.post_wav(wav_bytes())
        self.assertEqual(r.status_code, 501)
        self.assertIn("WHISPER=0", r.json()["detail"])

    def test_with_voice_on(self):
        """Pretend Whisper is available, without loading it, to reach the later checks."""
        real_available, real_transcribe = speech.available, speech.transcribe
        speech.available = lambda: (True, "")
        speech.transcribe = lambda data: {"text": "drop the ball", "seconds": 1.0}
        try:
            with self.subTest("too large"):
                self.assertEqual(self.post_wav(b"\0" * 2_000_001).status_code, 413)
            with self.subTest("good recording"):
                r = self.post_wav(wav_bytes())
                self.assertEqual(r.status_code, 200)
                self.assertEqual(r.json()["text"], "drop the ball")
            speech.transcribe = real_transcribe  # the real one rejects bad audio before needing the model
            with self.subTest("8-bit audio"):
                self.assertEqual(self.post_wav(wav_bytes(sampwidth=1)).status_code, 400)
            with self.subTest("too long"):
                r = self.post_wav(wav_bytes(seconds=speech.MAX_SECONDS + 1))
                self.assertEqual(r.status_code, 400)
                self.assertIn("longer than", r.json()["detail"])
        finally:
            speech.available, speech.transcribe = real_available, real_transcribe


class SpeechTests(unittest.TestCase):
    def test_mono_16k_passes_through(self):
        audio = speech.wav_to_audio(wav_bytes(seconds=0.5, value=16384))
        self.assertEqual(audio.dtype, np.float32)
        self.assertEqual(len(audio), 8000)
        self.assertAlmostEqual(float(audio[0]), 0.5, places=4)

    def test_stereo_44k_is_mixed_and_resampled(self):
        audio = speech.wav_to_audio(wav_bytes(seconds=1.0, rate=44100, channels=2))
        self.assertAlmostEqual(len(audio), 16000, delta=1)

    def test_too_short_skips_the_model(self):
        # Under 0.3 s returns before the model would load, so this works with no model installed.
        result = speech.transcribe(wav_bytes(seconds=0.1))
        self.assertEqual(result["text"], "")
        self.assertEqual(result["note"], "too short")


class QuestionLogTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._saved = questionlog.ENABLED, questionlog.LOG_DIR
        questionlog.ENABLED, questionlog.LOG_DIR = True, Path(self._tmp.name)

    def tearDown(self):
        questionlog.ENABLED, questionlog.LOG_DIR = self._saved
        self._tmp.cleanup()

    def entries(self):
        files = list(Path(self._tmp.name).glob("*.jsonl"))
        if not files:
            return []
        return [json.loads(line) for line in files[0].read_text(encoding="utf-8").splitlines()]

    def test_plain_question(self):
        questionlog.log_request("10.0.0.5", [{"role": "user", "content": "Drop a ball."}])
        [entry] = self.entries()
        self.assertEqual(entry["headset"], "10.0.0.5")
        self.assertEqual(entry["question"], "Drop a ball.")

    def test_lab_state_kept_apart_from_question(self):
        questionlog.log_request("h", [{"role": "user", "content": [
            {"type": "text", "text": "Make it heavier."},
            {"type": "text", "text": "<lab_state>ball #1, 1 kg</lab_state>"},
        ]}])
        [entry] = self.entries()
        self.assertEqual(entry["question"], "Make it heavier.")
        self.assertEqual(entry["lab_state"], "ball #1, 1 kg")

    def test_tool_results_are_not_logged_as_questions(self):
        questionlog.log_request("h", [{"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "t", "content": "ok"}]}])
        self.assertEqual(self.entries(), [])

    def test_response_lists_text_tools_and_tokens(self):
        questionlog.log_response("h", {
            "content": [{"type": "text", "text": "Done."},
                        {"type": "tool_use", "name": "spawn_object", "id": "t", "input": {}}],
            "stop_reason": "tool_use",
            "usage": {"input_tokens": 100, "output_tokens": 20, "cache_read_input_tokens": 80},
        })
        [entry] = self.entries()
        self.assertEqual(entry["reply"], "Done.")
        self.assertEqual(entry["tools"], ["spawn_object"])
        self.assertEqual(entry["tokens"]["cache_read_input_tokens"], 80)

    def test_off_by_default_writes_nothing(self):
        questionlog.ENABLED = False
        questionlog.log_request("h", [{"role": "user", "content": "hi"}])
        self.assertEqual(self.entries(), [])


class DiscoveryTests(unittest.TestCase):
    def test_signature_matches_documented_format(self):
        expected = hmac.new(b"secret", b"vr-lab-proxy|192.168.1.20|8000|1700000000", hashlib.sha256).hexdigest()
        self.assertEqual(discovery.sign("secret", "192.168.1.20", 8000, 1700000000), expected)

    def test_signature_changes_with_each_field(self):
        base = discovery.sign("secret", "192.168.1.20", 8000, 1700000000)
        self.assertNotEqual(base, discovery.sign("other", "192.168.1.20", 8000, 1700000000))
        self.assertNotEqual(base, discovery.sign("secret", "192.168.1.21", 8000, 1700000000))
        self.assertNotEqual(base, discovery.sign("secret", "192.168.1.20", 8001, 1700000000))
        self.assertNotEqual(base, discovery.sign("secret", "192.168.1.20", 8000, 1700000001))

    def test_local_addresses_skip_loopback_and_link_local(self):
        for addr in discovery.local_ipv4_addresses():
            self.assertFalse(addr.startswith(("127.", "169.254.")), addr)


if __name__ == "__main__":
    unittest.main()
