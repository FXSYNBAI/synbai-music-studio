"""Individual CUDA/runtime probes run against a real GPU.

Each probe takes the ``torch`` module and returns a :class:`ProbeResult`; probes never raise.
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from typing import Any, Callable, Dict

MATMUL_SIZE = 1024
LOWP_REL_TOL = 2e-2  # bf16/fp16 vs fp32 reference
TF32_REL_TOL = 5e-3


@dataclass
class ProbeResult:
    """Outcome of one probe."""

    name: str
    ok: bool
    detail: str
    seconds: float

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to a JSON-compatible dict."""
        return asdict(self)


def run_probe(name: str, fn: Callable[[], str]) -> ProbeResult:
    """Execute ``fn`` (returns a detail string, raises on failure) and time it."""
    start = time.perf_counter()
    try:
        detail, ok = fn(), True
    except Exception as exc:  # noqa: BLE001 - a probe must report, not crash
        detail, ok = f"{type(exc).__name__}: {exc}", False
    return ProbeResult(name, ok, detail, round(time.perf_counter() - start, 4))


def _rel_err(torch: Any, got: Any, ref: Any) -> float:
    """Relative Frobenius error of ``got`` against ``ref`` (both cast to fp32)."""
    got, ref = got.float(), ref.float()
    return float(torch.linalg.norm(got - ref) / torch.linalg.norm(ref))


def check_device(torch: Any) -> str:
    """CUDA must be available and the device arch present in the build's arch list."""
    if not torch.cuda.is_available():
        raise RuntimeError("torch.cuda.is_available() is False")
    major, minor = torch.cuda.get_device_capability(0)
    tag = f"sm_{major}{minor}"
    if tag not in torch.cuda.get_arch_list():
        raise RuntimeError(f"{tag} not in arch list {torch.cuda.get_arch_list()}")
    return f"{torch.cuda.get_device_name(0)} {tag}, torch {torch.__version__}, cuda {torch.version.cuda}"


def check_kernel(torch: Any) -> str:
    """Launch a real elementwise kernel and compare with the CPU result."""
    x = torch.arange(1 << 20, dtype=torch.float32)
    gpu = (x.cuda() * 3.0 + 1.0).sin().cpu()
    if not torch.allclose(gpu, (x * 3.0 + 1.0).sin(), atol=1e-4):
        raise RuntimeError("GPU elementwise result differs from CPU")
    torch.cuda.synchronize()
    return "elementwise kernel matches CPU"


def _check_matmul(torch: Any, dtype: Any) -> str:
    """Low-precision GPU matmul vs an fp32 GPU reference."""
    gen = torch.Generator(device="cuda").manual_seed(0)
    a = torch.randn(MATMUL_SIZE, MATMUL_SIZE, device="cuda", generator=gen)
    b = torch.randn(MATMUL_SIZE, MATMUL_SIZE, device="cuda", generator=gen)
    torch.backends.cuda.matmul.allow_tf32 = False
    err = _rel_err(torch, a.to(dtype) @ b.to(dtype), a @ b)
    if err > LOWP_REL_TOL:
        raise RuntimeError(f"relative error {err:.4f} > {LOWP_REL_TOL}")
    return f"rel_err={err:.5f}"


def check_matmul_bf16(torch: Any) -> str:
    """BF16 matmul accuracy."""
    return _check_matmul(torch, torch.bfloat16)


def check_matmul_fp16(torch: Any) -> str:
    """FP16 matmul accuracy."""
    return _check_matmul(torch, torch.float16)


def check_tf32(torch: Any) -> str:
    """FP32 matmul with TF32 enabled stays close to strict FP32."""
    a = torch.randn(MATMUL_SIZE, MATMUL_SIZE, device="cuda")
    b = torch.randn(MATMUL_SIZE, MATMUL_SIZE, device="cuda")
    torch.backends.cuda.matmul.allow_tf32 = False
    ref = a @ b
    torch.backends.cuda.matmul.allow_tf32 = True
    try:
        err = _rel_err(torch, a @ b, ref)
    finally:
        torch.backends.cuda.matmul.allow_tf32 = False
    if err > TF32_REL_TOL:
        raise RuntimeError(f"relative error {err:.4f} > {TF32_REL_TOL}")
    return f"rel_err={err:.5f}"


def check_sdpa(torch: Any) -> str:
    """BF16 scaled_dot_product_attention vs an explicit fp32 softmax reference."""
    q, k, v = (torch.randn(1, 8, 256, 64, device="cuda") for _ in range(3))
    ref = torch.softmax(q @ k.transpose(-2, -1) / 8.0, dim=-1) @ v
    out = torch.nn.functional.scaled_dot_product_attention(q.bfloat16(), k.bfloat16(), v.bfloat16())
    err = _rel_err(torch, out, ref)
    if err > LOWP_REL_TOL:
        raise RuntimeError(f"relative error {err:.4f} > {LOWP_REL_TOL}")
    return f"rel_err={err:.5f}"
