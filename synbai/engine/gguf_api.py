"""HTTP client for the loopback ACE-Step C++ GGUF server."""

import io
import ipaddress
import json
import time
import uuid
import wave
from email import policy
from email.parser import BytesParser
from typing import Any, Callable, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

import numpy as np
import torch

from acestep.audio_utils import normalize_audio
from acestep.inference import GenerationConfig, GenerationParams, GenerationResult
from synbai.engine.gguf_request import build_gguf_request


class GGUFAPIError(RuntimeError):
    """Raised when the loopback GGUF HTTP API returns an invalid result."""


class GGUFClient:
    """Submit compatible generation jobs and convert their result to ACE-Step form."""

    def __init__(
        self,
        base_url: str,
        *,
        request_timeout: float = 30.0,
        job_timeout: float = 3600.0,
        poll_interval: float = 0.5,
    ) -> None:
        """Create a client for one loopback server URL."""
        parsed_url = urlsplit(base_url)
        hostname = parsed_url.hostname or ""
        try:
            is_loopback = ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            is_loopback = hostname.lower() == "localhost"
        if (
            parsed_url.scheme != "http"
            or not is_loopback
            or parsed_url.username is not None
            or parsed_url.password is not None
            or parsed_url.path not in ("", "/")
            or parsed_url.query
            or parsed_url.fragment
        ):
            raise ValueError("GGUF API URL must be an HTTP loopback origin")
        self._base_url = base_url.rstrip("/")
        self._request_timeout = request_timeout
        self._job_timeout = job_timeout
        self._poll_interval = poll_interval

    def generate(
        self,
        params: GenerationParams,
        config: GenerationConfig,
        *,
        auto_score: bool = False,
        auto_lrc: bool = False,
        allow_gguf: bool = True,
        progress: Optional[Callable] = None,
    ) -> GenerationResult:
        """Run LM and synth jobs, returning the Python generation result shape."""
        request = build_gguf_request(
            params,
            config,
            auto_score=auto_score,
            auto_lrc=auto_lrc,
            allow_gguf=allow_gguf,
        )
        if request["audio_codes"]:
            lm_result = request
        else:
            self._report(progress, 0.05, "GGUF: generating lyrics and audio codes")
            lm_result = self._run_json_job("lm", request, progress, 0.1, 0.45)

        synth_request = {
            **lm_result,
            "task_type": "text2music",
            "output_format": "wav16",
            "synth_model": request["synth_model"],
        }
        self._report(progress, 0.5, "GGUF: synthesizing audio")
        synth_body, content_type = self._run_raw_job(
            "synth", synth_request, progress, 0.55, 0.9
        )
        audio_bytes = parse_synth_audio(synth_body, content_type)
        audio_tensor, sample_rate = decode_wav16(audio_bytes)
        if params.enable_normalization:
            audio_tensor = normalize_audio(audio_tensor, params.normalization_db)

        metadata = map_lm_metadata(lm_result)
        actual_seed = lm_result.get("seed", request["seed"])
        audio_params = params.to_dict()
        audio_params.update(
            {
                "seed": actual_seed,
                "audio_codes": lm_result.get("audio_codes", request["audio_codes"]),
            }
        )
        self._report(progress, 0.9, "GGUF: generation complete")
        return GenerationResult(
            audios=[
                {
                    "path": "",
                    "tensor": audio_tensor,
                    "key": uuid.uuid4().hex,
                    "sample_rate": sample_rate,
                    "params": audio_params,
                }
            ],
            status_message="GGUF backend generation complete.",
            extra_outputs={
                "seed_value": str(actual_seed),
                "lm_metadata": metadata,
                "time_costs": {},
            },
            success=True,
        )

    def _run_json_job(
        self,
        endpoint: str,
        payload: dict[str, Any],
        progress: Optional[Callable],
        progress_start: float,
        progress_end: float,
    ) -> dict[str, Any]:
        """Submit a job and decode its JSON result."""
        body, _ = self._run_job(endpoint, payload, progress, progress_start, progress_end)
        result = json.loads(body)
        if isinstance(result, list):
            if len(result) != 1:
                raise GGUFAPIError(f"/{endpoint} returned {len(result)} requests; expected one")
            result = result[0]
        if not isinstance(result, dict):
            raise GGUFAPIError(f"/{endpoint} returned an invalid JSON result")
        return result

    def _run_raw_job(
        self,
        endpoint: str,
        payload: dict[str, Any],
        progress: Optional[Callable],
        progress_start: float,
        progress_end: float,
    ) -> tuple[bytes, str]:
        """Submit a job and return its response bytes and content type."""
        return self._run_job(endpoint, payload, progress, progress_start, progress_end)

    def _run_job(
        self,
        endpoint: str,
        payload: dict[str, Any],
        progress: Optional[Callable],
        progress_start: float,
        progress_end: float,
    ) -> tuple[bytes, str]:
        """Submit an asynchronous server job, wait for completion, and fetch it."""
        body, _ = self._request("POST", f"/{endpoint}", payload)
        try:
            submission = json.loads(body)
        except json.JSONDecodeError as error:
            raise GGUFAPIError(f"/{endpoint} did not return a job id") from error
        job_id = (
            submission.get("id", submission.get("job_id"))
            if isinstance(submission, dict)
            else None
        )
        if not isinstance(job_id, (str, int)) or not str(job_id):
            raise GGUFAPIError(f"/{endpoint} did not return a job id")

        deadline = time.monotonic() + self._job_timeout
        status_url = f"/job?{urlencode({'id': job_id})}"
        while time.monotonic() < deadline:
            status_body, _ = self._request("GET", status_url)
            status = json.loads(status_body)
            state = status.get("status")
            if state in {"done", "completed"}:
                result_url = f"/job?{urlencode({'id': job_id, 'result': 1})}"
                return self._request("GET", result_url)
            if state in {"error", "failed", "cancelled"}:
                raise GGUFAPIError(status.get("error", f"GGUF job {state}"))
            if state not in {"queued", "pending", "running"}:
                raise GGUFAPIError(f"GGUF job returned unexpected status: {state!r}")
            elapsed = max(0.0, 1.0 - (deadline - time.monotonic()) / self._job_timeout)
            fraction = progress_start + (progress_end - progress_start) * elapsed
            self._report(progress, fraction, f"GGUF: {endpoint} job running")
            time.sleep(self._poll_interval)
        raise TimeoutError(f"GGUF /{endpoint} job timed out")

    def _request(
        self,
        method: str,
        path: str,
        payload: Optional[dict[str, Any]] = None,
    ) -> tuple[bytes, str]:
        """Send one local HTTP request and surface transport/server errors."""
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = Request(
            f"{self._base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json"} if data is not None else {},
            method=method,
        )
        try:
            with urlopen(request, timeout=self._request_timeout) as response:
                return response.read(), response.headers.get("Content-Type", "")
        except HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            try:
                detail = json.loads(detail).get("error", detail)
            except json.JSONDecodeError:
                pass
            raise GGUFAPIError(f"GGUF HTTP {error.code}: {detail}") from error
        except URLError as error:
            raise GGUFAPIError(f"GGUF server request failed: {error.reason}") from error

    @staticmethod
    def _report(progress: Optional[Callable], value: float, description: str) -> None:
        """Send progress updates when a Gradio callback is available."""
        if progress is not None:
            progress(value, desc=description)


def map_lm_metadata(request: dict[str, Any]) -> dict[str, Any]:
    """Map the enriched AceRequest into fields used by the existing result UI."""
    return {
        "caption": request.get("caption", ""),
        "lyrics": request.get("lyrics", ""),
        "bpm": request.get("bpm"),
        "duration": request.get("duration"),
        "keyscale": request.get("keyscale", ""),
        "timesignature": request.get("timesignature", ""),
        "vocal_language": request.get("vocal_language", ""),
    }


def parse_synth_audio(body: bytes, content_type: str) -> bytes:
    """Extract the first generated audio payload from the synth response."""
    if content_type.lower().startswith("audio/"):
        return body
    headers = (
        f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n"
    ).encode("ascii")
    message = BytesParser(policy=policy.default).parsebytes(headers + body)
    if not message.is_multipart():
        raise GGUFAPIError("GGUF synth response was not multipart audio")
    for part in message.iter_parts():
        part_type = part.get_content_type().lower()
        filename = part.get_filename() or ""
        if part_type.startswith("audio/") or filename.lower().endswith((".wav", ".mp3")):
            audio = part.get_payload(decode=True)
            if audio:
                return audio
    raise GGUFAPIError("GGUF synth response contained no audio part")


def decode_wav16(audio_bytes: bytes) -> tuple[torch.Tensor, int]:
    """Decode a PCM16 WAV payload into a channels-first CPU float tensor."""
    try:
        with wave.open(io.BytesIO(audio_bytes), "rb") as wav:
            channels = wav.getnchannels()
            sample_rate = wav.getframerate()
            sample_width = wav.getsampwidth()
            frames = wav.readframes(wav.getnframes())
    except (wave.Error, EOFError) as error:
        raise GGUFAPIError(f"GGUF returned an invalid WAV: {error}") from error
    if sample_width != 2 or channels < 1:
        raise GGUFAPIError("GGUF response must be interleaved PCM16 WAV")
    samples = np.frombuffer(frames, dtype="<i2")
    if samples.size % channels:
        raise GGUFAPIError("GGUF WAV contains an incomplete audio frame")
    samples = samples.reshape(-1, channels).astype(np.float32) / 32768.0
    tensor = torch.from_numpy(samples.T.copy())
    return tensor, sample_rate
