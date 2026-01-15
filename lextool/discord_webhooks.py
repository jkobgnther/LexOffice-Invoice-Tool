from __future__ import annotations

import os
from typing import Any, Dict, Optional

import requests
from dotenv import load_dotenv

from .utils import format_price


# Load environment variables from a .env file if present.
load_dotenv()


def _get_webhook_url(env_var_name: str = "DISCORD_WEBHOOK_URL") -> str:

    webhook_url = os.getenv(env_var_name, "").strip()
    if not webhook_url:
        raise RuntimeError(
            f"Missing Discord webhook URL. Set {env_var_name} in your environment or .env file."
        )
    return webhook_url


def send_discord_webhook(
    content: Optional[str] = None,
    username: Optional[str] = None,
    embeds: Optional[list[Dict[str, Any]]] = None,
    avatar_url: Optional[str] = None,
    tts: bool = False,
    env_var_name: str = "DISCORD_WEBHOOK_URL",
) -> requests.Response:

    webhook_url = _get_webhook_url(env_var_name)

    payload: Dict[str, Any] = {}
    if content is not None:
        payload["content"] = content
    if username is not None:
        payload["username"] = username
    if avatar_url is not None:
        payload["avatar_url"] = avatar_url
    if embeds is not None:
        payload["embeds"] = embeds
    if tts:
        payload["tts"] = True

    headers = {"Content-Type": "application/json"}
    response = requests.post(webhook_url, json=payload, headers=headers, timeout=15)
    try:
        response.raise_for_status()
    except requests.HTTPError as exc:
        # Attach response text for easier debugging
        raise RuntimeError(
            f"Discord webhook failed with status {response.status_code}: {response.text}"
        ) from exc
    return response


def send_task_success(
    task_name: str,
    message: Optional[str] = None,
    *,
    username: str = "LexTool",
    env_var_name: str = "DISCORD_WEBHOOK_URL",
) -> requests.Response:

    base_content = f"✅ Task succeeded: {task_name}"
    if message:
        base_content = f"{base_content}\n{message}"

    # Simple green embed for better visibility in Discord
    embeds = [
        {
            "title": "Task Completed",
            "description": base_content,
            "color": 0x57F287,  # Discord green
        }
    ]

    return send_discord_webhook(
        content=None,
        username=username,
        embeds=embeds,
        env_var_name=env_var_name,
    )


def send_invoice_success(
    *,
    order_number: Optional[str],
    invoice_number: Optional[str],
    price_parsed: Optional[float],
    price_sheet: Optional[float],
    price_used: Optional[float],
    currency: Optional[str] = "EUR",
    username: str = "LexTool",
    env_var_name: str = "DISCORD_WEBHOOK_URL",
) -> requests.Response:

    fields: list[Dict[str, Any]] = []
    fields.append({"name": "Order Number", "value": str(order_number or "-"), "inline": True})
    fields.append({"name": "Invoice Number", "value": str(invoice_number or "-"), "inline": True})
    fields.append({"name": "Currency", "value": str(currency or "-"), "inline": True})

    fields.append({"name": "Price (Parsed)", "value": format_price(price_parsed), "inline": True})
    fields.append({"name": "Price (Sheets)", "value": format_price(price_sheet), "inline": True})
    fields.append({"name": "Price (Used)", "value": format_price(price_used), "inline": True})

    embeds = [
        {
            "title": "Invoice Processed",
            "description": "✅ Successfully processed invoice and created voucher",
            "color": 0x57F287,
            "fields": fields,
        }
    ]

    return send_discord_webhook(
        content=None,
        username=username,
        embeds=embeds,
        env_var_name=env_var_name,
    )


def send_sheet_update_warning(
    *,
    order_number: Optional[str],
    invoice_number: Optional[str],
    reason: Optional[str] = None,
    username: str = "LexTool",
    env_var_name: str = "DISCORD_WEBHOOK_URL",
) -> requests.Response:

    description = "⚠️ Failed to update 'In LexOffice' status in Google Sheets."
    if reason:
        description = f"{description}\n{reason}"

    fields: list[Dict[str, Any]] = [
        {"name": "Order Number", "value": str(order_number or "-"), "inline": True},
        {"name": "Invoice Number", "value": str(invoice_number or "-"), "inline": True},
    ]

    embeds = [
        {
            "title": "Sheets Update Warning",
            "description": description,
            "color": 0xFA361A,  # Red warning
            "fields": fields,
        }
    ]

    return send_discord_webhook(
        content=None,
        username=username,
        embeds=embeds,
        env_var_name=env_var_name,
    )


def send_invoice_exists(
    *,
    order_number: Optional[str],
    invoice_number: Optional[str],
    price_parsed: Optional[float],
    price_sheet: Optional[float],
    currency: Optional[str] = "EUR",
    username: str = "LexTool",
    env_var_name: str = "DISCORD_WEBHOOK_URL",
) -> requests.Response:

    fields: list[Dict[str, Any]] = [
        {"name": "Order Number", "value": str(order_number or "-"), "inline": True},
        {"name": "Invoice Number", "value": str(invoice_number or "-"), "inline": True},
        {"name": "Currency", "value": str(currency or "-"), "inline": True},
        {"name": "Price (Parsed)", "value": format_price(price_parsed), "inline": True},
        {"name": "Price (Sheets)", "value": format_price(price_sheet), "inline": True},
    ]

    embeds = [
        {
            "title": "Invoice Already Exists",
            "description": "⚠️ Voucher with this invoice number already exists. Skipping creation.",
            "color": 0xFEE75C,  # Discord yellow
            "fields": fields,
        }
    ]

    return send_discord_webhook(
        content=None,
        username=username,
        embeds=embeds,
        env_var_name=env_var_name,
    )



