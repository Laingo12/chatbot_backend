"""
Wrapper autour de l'API Meta Graph (WhatsApp Cloud API).
Chaque client (PME) a son propre `whatsapp_phone_number_id` et
`whatsapp_access_token` (obtenus via Embedded Signup) — voir Client en DB.
"""
import logging

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


async def send_text_message(phone_number_id: str, access_token: str, to: str, body: str) -> bool:
    """Envoie un message texte libre (fenêtre de 24h de conversation active)."""
    url = f"{settings.META_GRAPH_BASE_URL}/{settings.META_GRAPH_API_VERSION}/{phone_number_id}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": body},
    }
    headers = {"Authorization": f"Bearer {access_token}"}

    async with httpx.AsyncClient(timeout=10) as client:
        try:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            return True
        except httpx.HTTPStatusError:
            logger.exception("Meta API a refusé l'envoi : %s", resp.text)
            return False
        except httpx.RequestError:
            logger.exception("Erreur réseau vers Meta API")
            return False


async def send_template_message(
    phone_number_id: str, access_token: str, to: str, template_name: str, lang: str = "fr", params: list[str] | None = None
) -> bool:
    """
    Envoie un message template pré-approuvé (ex: confirmation de RDV, rappel).
    Nécessaire hors de la fenêtre de 24h ou pour les notifications Palier 3.
    """
    url = f"{settings.META_GRAPH_BASE_URL}/{settings.META_GRAPH_API_VERSION}/{phone_number_id}/messages"
    components = []
    if params:
        components.append({
            "type": "body",
            "parameters": [{"type": "text", "text": p} for p in params],
        })

    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "template",
        "template": {"name": template_name, "language": {"code": lang}, "components": components},
    }
    headers = {"Authorization": f"Bearer {access_token}"}

    async with httpx.AsyncClient(timeout=10) as client:
        try:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            return True
        except httpx.HTTPStatusError:
            logger.exception("Meta API a refusé le template : %s", resp.text)
            return False
        except httpx.RequestError:
            logger.exception("Erreur réseau vers Meta API")
            return False
