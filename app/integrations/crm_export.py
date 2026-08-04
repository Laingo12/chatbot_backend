"""
Export d'un lead vers le CRM ou le Google Sheet du client.
Implémentation volontairement simple : un POST HTTP générique vers une URL
webhook configurée par client (Zapier, Make, Google Apps Script, endpoint CRM...).
"""
import logging

import httpx

from app.models.db_models import Lead

logger = logging.getLogger(__name__)


async def export_lead(webhook_url: str, lead: Lead) -> bool:
    if not webhook_url:
        logger.warning("Pas de webhook_url CRM configuré pour client_id=%s, export ignoré", lead.client_id)
        return False

    payload = {
        "nom": lead.nom,
        "telephone": lead.contact_phone,
        "besoin": lead.besoin,
        "date": lead.created_at.isoformat(),
    }

    async with httpx.AsyncClient(timeout=10) as client:
        try:
            resp = await client.post(webhook_url, json=payload)
            resp.raise_for_status()
            return True
        except httpx.HTTPError:
            logger.exception("Échec de l'export du lead id=%s vers le CRM", lead.id)
            return False
