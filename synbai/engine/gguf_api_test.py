"""Static and mocked tests for GGUF request and result mapping."""

import json
import unittest
import wave
from io import BytesIO
from unittest.mock import patch

import torch

from acestep.inference import GenerationConfig, GenerationParams
from synbai.engine.gguf_api import (
    GGUFAPIError,
    GGUFClient,
    decode_wav16,
    map_lm_metadata,
    parse_synth_audio,
)
from synbai.engine.gguf_request import UnsupportedGGUFRequest, build_gguf_request


def _wav16() -> bytes:
    """Create a tiny stereo PCM16 fixture without audio inference."""
    buffer = BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(48000)
        wav.writeframes(b"\x00\x00\xff\x7f\x00\x80\x00\x00")
    return buffer.getvalue()


def _multipart_audio(audio: bytes) -> tuple[bytes, str]:
    """Build the audio-plus-latent response shape documented by ace-server."""
    boundary = "gguf-test-boundary"
    body = (
        f"--{boundary}\r\nContent-Type: audio/wav\r\n"
        "Content-Disposition: attachment; filename=track.wav\r\n\r\n"
    ).encode() + audio + (
        f"\r\n--{boundary}\r\nContent-Type: application/octet-stream\r\n\r\n"
        "latent-placeholder\r\n"
        f"--{boundary}--\r\n"
    ).encode()
    return body, f'multipart/mixed; boundary="{boundary}"'


class GGUFRequestMappingTests(unittest.TestCase):
    """Validate compatible settings and explicit Python-backend fallbacks."""

    def setUp(self):
        """Create a standard compatible text-to-music request."""
        self.params = GenerationParams(
            task_type="text2music",
            caption="warm acoustic pop",
            lyrics="[Instrumental]",
            bpm=96,
            keyscale="C minor",
            timesignature="4",
            vocal_language="unknown",
            duration=90,
            guidance_scale=1.0,
            infer_method="sde",
            thinking=True,
            use_cot_metas=True,
            use_cot_language=True,
            use_cot_caption=False,
            enable_normalization=False,
        )
        self.config = GenerationConfig(batch_size=1, use_random_seed=False, seeds=[42])

    def test_builds_pinned_turbo_request_and_maps_auto_language(self):
        """Map defaults to the approved quantized model pair."""
        request = build_gguf_request(self.params, self.config)
        self.assertEqual(request["synth_model"], "acestep-v15-turbo-Q8_0.gguf")
        self.assertEqual(request["lm_model"], "acestep-5Hz-lm-4B-Q8_0.gguf")
        self.assertEqual(request["seed"], 42)
        self.assertEqual(request["lm_seed"], 42)
        self.assertEqual(request["solver"], "sde")
        self.assertEqual(request["vocal_language"], "")
        self.assertEqual(request["output_format"], "wav16")

    def test_explicit_audio_codes_skip_lm_when_python_cot_is_disabled(self):
        """Allow the supported direct-code path without the LM."""
        self.params.thinking = False
        self.params.audio_codes = "12,34,56"
        self.params.use_cot_metas = False
        self.params.use_cot_language = False
        request = build_gguf_request(self.params, self.config)
        self.assertEqual(request["audio_codes"], "12,34,56")

    def test_random_seed_sentinel_is_supported_without_random_checkbox(self):
        """Preserve ACE-Step's -1 random-seed sentinel when no seed is entered."""
        self.config.use_random_seed = False
        self.config.seeds = None
        self.params.seed = -1
        request = build_gguf_request(self.params, self.config)
        self.assertEqual(request["seed"], -1)

    def test_unsupported_parameters_preserve_python_backend(self):
        """Reject incompatible inputs so the caller can use Python instead."""
        self.params.task_type = "cover"
        with self.assertRaisesRegex(UnsupportedGGUFRequest, "not supported"):
            build_gguf_request(self.params, self.config)

        self.params.task_type = "text2music"
        self.params.guidance_scale = 7.0
        with self.assertRaisesRegex(UnsupportedGGUFRequest, "guidance scale"):
            build_gguf_request(self.params, self.config)

        self.params.guidance_scale = 1.0
        with self.assertRaisesRegex(UnsupportedGGUFRequest, "scoring"):
            build_gguf_request(self.params, self.config, auto_score=True)


class GGUFResultMappingTests(unittest.TestCase):
    """Validate API payload conversion without launching a server or model."""

    def test_client_rejects_non_loopback_server_urls(self):
        """Prevent API requests from being redirected to remote hosts."""
        with self.assertRaisesRegex(ValueError, "loopback"):
            GGUFClient("http://example.com:8000")

    def test_decodes_stereo_wav16_to_channels_first_tensor(self):
        """Convert PCM16 samples into the tensor shape expected by Gradio."""
        tensor, sample_rate = decode_wav16(_wav16())
        self.assertEqual(sample_rate, 48000)
        self.assertEqual(tuple(tensor.shape), (2, 2))
        self.assertTrue(torch.isfinite(tensor).all())

    def test_maps_enriched_metadata_and_synth_audio(self):
        """Map asynchronous LM and synth replies into GenerationResult."""
        enriched = {
            "caption": "expanded caption",
            "lyrics": "[Instrumental]",
            "audio_codes": "12,34,56",
            "seed": 174,
            "bpm": 96,
            "duration": 90,
            "keyscale": "C minor",
            "timesignature": "4",
            "vocal_language": "unknown",
        }
        audio_body, content_type = _multipart_audio(_wav16())
        responses = [
            (b'{"id":"lm-1"}', "application/json"),
            (b'{"status":"done"}', "application/json"),
            (json.dumps([enriched]).encode(), "application/json"),
            (b'{"id":"synth-1"}', "application/json"),
            (b'{"status":"done"}', "application/json"),
            (audio_body, content_type),
        ]
        client = GGUFClient("http://127.0.0.1:8000", poll_interval=0)
        params = GenerationParams(
            caption="warm acoustic pop",
            lyrics="[Instrumental]",
            keyscale="C minor",
            guidance_scale=1.0,
            enable_normalization=False,
            use_cot_caption=False,
        )
        config = GenerationConfig(batch_size=1, use_random_seed=True)
        with patch.object(client, "_request", side_effect=responses):
            result = client.generate(params, config)

        self.assertTrue(result.success)
        self.assertEqual(result.audios[0]["sample_rate"], 48000)
        self.assertEqual(result.audios[0]["params"]["audio_codes"], "12,34,56")
        self.assertEqual(result.audios[0]["params"]["seed"], 174)
        self.assertEqual(result.extra_outputs["seed_value"], "174")
        self.assertEqual(result.extra_outputs["lm_metadata"], map_lm_metadata(enriched))
        self.assertEqual(tuple(result.audios[0]["tensor"].shape), (2, 2))

    def test_rejects_multipart_without_audio_part(self):
        """Reject a multipart synth response that contains no audio."""
        body, content_type = _multipart_audio(b"")
        with self.assertRaises(GGUFAPIError):
            parse_synth_audio(body, content_type)


if __name__ == "__main__":
    unittest.main()
