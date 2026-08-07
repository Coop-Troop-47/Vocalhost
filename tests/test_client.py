import base64
import unittest
from unittest import mock

from vocalhost.client import VocalhostError, _audio_result, synthesize


def _make_response(content: bytes, content_type: str, url: str = "http://127.0.0.1:8000/tts", json_body: object | None = None):
    response = mock.Mock()
    response.content = content
    response.headers = {"content-type": content_type}
    response.url = url
    response.json = mock.Mock(return_value=json_body) if json_body is not None else mock.Mock(side_effect=ValueError("no json"))
    return response


class AudioResultTests(unittest.TestCase):
    def test_raw_audio_bytes(self):
        path = _audio_result(_make_response(b"RIFF....WAVE", "audio/wav"))
        with open(path, "rb") as handle:
            self.assertEqual(handle.read(), b"RIFF....WAVE")

    def test_parameterized_content_type(self):
        path = _audio_result(_make_response(b"\xff\xfb\x90", "audio/mpeg; charset=binary"))
        self.assertTrue(path.endswith(".mp3"), path)
        with open(path, "rb") as handle:
            self.assertEqual(handle.read(), b"\xff\xfb\x90")

    def test_missing_content_type_raw_fallback(self):
        path = _audio_result(_make_response(b"RIFF....WAVE", ""))
        self.assertTrue(path.endswith(".wav"), path)

    def test_base64_json(self):
        data = base64.b64encode(b"WAVE-DATA").decode("ascii")
        body = ("{\"audio\": \"%s\"}" % data).encode("ascii")
        path = _audio_result(_make_response(body, "application/json", json_body={"audio": data}))
        with open(path, "rb") as handle:
            self.assertEqual(handle.read(), b"WAVE-DATA")

    def test_non_object_json_is_rejected(self):
        with self.assertRaisesRegex(VocalhostError, "not an object"):
            _audio_result(_make_response(b'["nope"]', "application/json", json_body=["nope"]))

    @mock.patch("vocalhost.client.requests.get")
    def test_relative_audio_url_is_resolved(self, get):
        nested = mock.Mock()
        nested.content = b"RIFF....WAVE"
        nested.headers = {"content-type": "audio/wav"}
        nested.raise_for_status = mock.Mock()
        get.return_value = nested
        path = _audio_result(
            _make_response(b'{"audio_url": "media/output.wav"}', "application/json",
                           url="http://127.0.0.1:8000/v1/audio/speech",
                           json_body={"audio_url": "media/output.wav"})
        )
        get.assert_called_once_with("http://127.0.0.1:8000/v1/audio/media/output.wav", timeout=120)
        with open(path, "rb") as handle:
            self.assertEqual(handle.read(), b"RIFF....WAVE")

    def test_bad_json_is_reported(self):
        with self.assertRaisesRegex(VocalhostError, "not return audio"):
            _audio_result(_make_response(b"<html>oops</html>", "text/html"))


class SynthesizePreflightTests(unittest.TestCase):
    def test_llama_runtime_requires_executable(self):
        with self.assertRaisesRegex(VocalhostError, "llama-server was not found"):
            synthesize(
                "Qwen3-TTS Base", "llama.cpp / GGUF", "no-such-llama-server-anywhere",
                "http://127.0.0.1:8000", "", "Qwen/Qwen3-TTS", "Hello", "default",
                None, "", 1.0, 0.7, 0.9, 0,
            )

    @mock.patch("vocalhost.client.requests.post")
    @mock.patch("vocalhost.client.find_llama_server", return_value="C:/llama-server.exe")
    def test_payload_contract(self, _find, post):
        response = mock.Mock()
        response.status_code = 200
        response.headers = {"content-type": "audio/wav"}
        response.content = b"RIFF....WAVE"
        post.return_value = response
        audio, message = synthesize(
            "Qwen3-TTS Base", "llama.cpp / GGUF", "C:/llama-server.exe",
            "http://127.0.0.1:8000", "sekret", "Qwen/Qwen3-TTS", "Hello there", "default",
            None, "", 1.1, 0.8, 0.95, 42,
        )
        self.assertTrue(audio.endswith(".wav"))
        self.assertIn("text to speech", message)
        args, kwargs = post.call_args
        self.assertEqual(args[0], "http://127.0.0.1:8000/v1/audio/speech")
        payload = kwargs["json"]
        self.assertEqual(payload["model"], "Qwen/Qwen3-TTS")
        self.assertEqual(payload["input"], "Hello there")
        self.assertEqual(payload["voice"], "default")
        self.assertEqual(payload["speed"], 1.1)
        self.assertEqual(payload["seed"], 42)
        self.assertNotIn("reference_audio", payload)
        self.assertEqual(kwargs["headers"], {"Authorization": "Bearer sekret"})


if __name__ == "__main__":
    unittest.main()
