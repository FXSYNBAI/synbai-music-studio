"""Developer tool: regenerate ``catalog.json`` from Hugging Face *metadata* (no weights).

``python -m synbai.models.build_catalog`` pins each repo to its current commit and
records exact files, sizes and checksums. Review the diff before committing.
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any, Dict, List, Optional

from synbai.models.catalog import CATALOG_PATH, catalog_from_dict

MAIN = "ACE-Step/Ace-Step1.5"
EXCLUDED = {".gitattributes", "README.md"}
ENGINE_MANAGED_SUFFIX = ".py"
_ACE = dict(license="mit", license_status="hf_tag_only_no_license_file", redistribution="unclear_not_redistributed")

# id, repo, source_subdir, target_dir, purpose, vram_gib, min_vram_gib, license overrides, base models
COMPONENTS: List[Dict[str, Any]] = [
    dict(id="dit-turbo", repo=MAIN, sub="acestep-v15-turbo", purpose="DiT turbo generator (default)", vram=4.7, min_vram=6.0),
    dict(id="vae", repo=MAIN, sub="vae", purpose="Audio VAE decoder/encoder", vram=0.33, min_vram=0.0),
    dict(id="text-encoder", repo=MAIN, sub="Qwen3-Embedding-0.6B", purpose="Text encoder (Qwen3-Embedding-0.6B copy)",
         vram=1.2, min_vram=0.0, lic=dict(license="apache-2.0", license_status="upstream_apache_2.0"),
         base=["Qwen/Qwen3-Embedding-0.6B"]),
    dict(id="lm-0.6b", repo="ACE-Step/acestep-5Hz-lm-0.6B", sub="", target="acestep-5Hz-lm-0.6B",
         purpose="5Hz planner LM 0.6B", vram=1.5, min_vram=6.0, base=["Qwen/Qwen3-0.6B"]),
    dict(id="lm-1.7b", repo=MAIN, sub="acestep-5Hz-lm-1.7B", purpose="5Hz planner LM 1.7B", vram=3.9, min_vram=12.0,
         base=["Qwen/Qwen3-1.7B"]),
    dict(id="lm-4b", repo="ACE-Step/acestep-5Hz-lm-4B", sub="", target="acestep-5Hz-lm-4B",
         purpose="5Hz planner LM 4B", vram=9.6, min_vram=20.0, base=["Qwen/Qwen3-4B"]),
    dict(id="dit-sft", repo="ACE-Step/acestep-v15-sft", sub="", target="acestep-v15-sft",
         purpose="DiT SFT (higher quality, more steps + CFG)", vram=5.3, min_vram=16.0),
    dict(id="dit-base", repo="ACE-Step/acestep-v15-base", sub="", target="acestep-v15-base",
         purpose="DiT base (more steps + CFG)", vram=5.3, min_vram=16.0),
]


def _sha256(sibling: Any) -> Optional[str]:
    """LFS sha256 of a repo sibling, if any."""
    lfs = getattr(sibling, "lfs", None)
    if not lfs:
        return None
    return lfs.get("sha256") if isinstance(lfs, dict) else getattr(lfs, "sha256", None)


def build_entry(spec: Dict[str, Any], info: Any) -> Dict[str, Any]:
    """Turn a component spec plus ``HfApi.model_info`` result into a catalog dict."""
    prefix = f"{spec['sub']}/" if spec["sub"] else ""
    files = []
    for s in info.siblings:
        name = s.rfilename
        if not name.startswith(prefix) or name in EXCLUDED or (not prefix and "/" in name):
            continue
        rel = name[len(prefix):]
        files.append(dict(path=rel, size=int(s.size), sha256=_sha256(s), git_sha1=s.blob_id,
                          engine_managed=rel.endswith(ENGINE_MANAGED_SUFFIX)))
    return dict(
        id=spec["id"], repo=spec["repo"], revision=info.sha, source_subdir=spec["sub"],
        target_dir=spec.get("target") or spec["sub"], purpose=spec["purpose"],
        license_url=f"https://huggingface.co/{spec['repo']}", **{**_ACE, **spec.get("lic", {})},
        vram_gib=spec["vram"], min_vram_gib=spec["min_vram"], files=files, base_models=spec.get("base", []),
    )


def build_catalog(api: Any, today: Optional[str] = None) -> Dict[str, Any]:
    """Fetch metadata once per repo and build a validated catalog dict."""
    infos: Dict[str, Any] = {}
    models = []
    for spec in COMPONENTS:
        if spec["repo"] not in infos:
            infos[spec["repo"]] = api.model_info(spec["repo"], files_metadata=True)
        models.append(build_entry(spec, infos[spec["repo"]]))
    data = {"version": today or date.today().isoformat(), "models": models}
    catalog_from_dict(data)  # validation; raises CatalogError on problems
    return data


def main() -> int:
    """Write catalog.json next to this module."""
    from huggingface_hub import HfApi

    data = build_catalog(HfApi())
    CATALOG_PATH.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    print(f"Wrote {CATALOG_PATH} ({len(data['models'])} models)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
