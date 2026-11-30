"""Render visible product attribution and legal links in the full UI."""

from __future__ import annotations

import gradio as gr

ACE_STEP_SOURCE = "https://github.com/ACE-Step/ACE-Step-1.5"
MIT_LICENSE = f"{ACE_STEP_SOURCE}/blob/main/LICENSE"
ATTRIBUTION = (
    "Synbai Music Studio includes software derived from ACE-Step 1.5, "
    "used under the MIT License."
)


def add_about_section(app: gr.Blocks) -> gr.Blocks:
    """Append a visible About section and return the unchanged app facade."""
    content = f"""
    <details class="synbai-about">
      <summary><strong>About &amp; Open-Source Licenses</strong></summary>
      <p>{ATTRIBUTION}</p>
      <p><a href="{ACE_STEP_SOURCE}" target="_blank">ACE-Step source</a> ·
      <a href="{MIT_LICENSE}" target="_blank">MIT License</a></p>
      <p>ACE-Step and third-party names and marks belong to their respective
      owners. No endorsement is implied. Model licenses are reviewed separately.</p>
    </details>
    """
    with app:
        gr.HTML(content)
    return app
