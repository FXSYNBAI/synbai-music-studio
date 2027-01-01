"""Render visible product attribution and legal links in the full UI."""

from __future__ import annotations

import math
from urllib.parse import quote

import gradio as gr

ACE_STEP_SOURCE = "https://github.com/ACE-Step/ACE-Step-1.5"
MIT_LICENSE = f"{ACE_STEP_SOURCE}/blob/main/LICENSE"
ATTRIBUTION = (
    "Synbai Music Studio includes software derived from ACE-Step 1.5, "
    "used under the MIT License."
)
PAYPAL_ACCOUNT = "lupoaicadacica@gmail.com"
MINIMUM_DONATION_EUR = 5.0
MAXIMUM_DONATION_EUR = 10000.0


def donation_url(amount: float) -> str:
    """Build a PayPal donation URL clamped to the supported EUR range."""
    try:
        value = float(amount)
    except (TypeError, ValueError):
        value = MINIMUM_DONATION_EUR
    if not math.isfinite(value):
        value = MINIMUM_DONATION_EUR
    value = min(MAXIMUM_DONATION_EUR, max(MINIMUM_DONATION_EUR, value))
    account = quote(PAYPAL_ACCOUNT, safe="")
    return (
        "https://www.paypal.com/donate/?business=" + account
        + "&currency_code=EUR&amount=" + format(value, ".2f")
    )


def _donation_button(amount: float) -> str:
    """Render the accessible donation action for the selected EUR amount."""
    url = donation_url(amount)
    return f"""
    <a class="synbai-support-button" href="{url}" target="_blank"
       rel="noopener noreferrer" aria-label="Support the Project with PayPal"
       style="display:inline-flex;align-items:center;justify-content:center;
       padding:12px 20px;border:1px solid #36d9ff;border-radius:999px;
       background:linear-gradient(100deg,#36d9ff,#9b6cff);color:#041022;
       font-weight:800;text-decoration:none;min-height:44px">
      Support the Project
    </a>
    """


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
        with gr.Group(elem_classes=["synbai-support-panel"]):
            gr.Markdown("### Support the Project\nYour support is optional. Minimum donation: **€5**.")
            with gr.Row():
                amount = gr.Number(
                    value=MINIMUM_DONATION_EUR,
                    minimum=MINIMUM_DONATION_EUR,
                    maximum=MAXIMUM_DONATION_EUR,
                    step=1,
                    precision=2,
                    label="Donation amount (EUR)",
                )
                donate = gr.HTML(_donation_button(MINIMUM_DONATION_EUR))
            amount.change(fn=_donation_button, inputs=amount, outputs=donate)
    return app
