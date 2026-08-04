"""
Endpoint webhook appelé par Meta (WhatsApp Cloud API).
GET  /webhook  -> vérification d'abonnement (challenge), exigée par Meta une fois à la config.
POST /webhook  -> réception des messages entrants, en temps réel.
"""
import logging
import json

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.models.db_models import Client
from app.models.schemas import WAWebhookPayload
from app.services.dispatcher import handle_incoming_message

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhook", tags=["webhook"])


@router.get("")
async def verify_webhook(
    hub_mode: str = Query(alias="hub.mode"),
    hub_verify_token: str = Query(alias="hub.verify_token"),
    hub_challenge: str = Query(alias="hub.challenge"),
    settings: Settings = Depends(get_settings),
):
    """Meta appelle cette route une seule fois, à l'activation du webhook dans l'app Developer."""
    if hub_mode == "subscribe" and hub_verify_token == settings.META_VERIFY_TOKEN:
        return Response(content=hub_challenge, media_type="text/plain")
    raise HTTPException(status_code=403, detail="Verify token invalide")


@router.post("")
async def receive_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    try:
        raw = await request.json()
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON body")
    payload = WAWebhookPayload(**raw)

    for msg in payload.extract_messages():
        client = await _get_client_by_phone_number_id(db, msg["phone_number_id"])
        if client is None:
            logger.warning("Message reçu pour un phone_number_id inconnu: %s", msg["phone_number_id"])
            continue
        background_tasks.add_task(_process_in_background, client.id, msg["from"], msg["text"])

    return {"status": "received"}


async def _get_client_by_phone_number_id(db: AsyncSession, phone_number_id: str) -> Client | None:
    result = await db.execute(select(Client).where(Client.whatsapp_phone_number_id == phone_number_id))
    return result.scalar_one_or_none()


async def _process_in_background(client_id: int, from_number: str, text: str) -> None:
    """Ouvre sa propre session DB (on est hors du cycle de vie de la requête d'origine)."""
    from app.core.database import AsyncSessionLocal  # import local pour éviter un cycle

    async with AsyncSessionLocal() as db:
        client = await db.get(Client, client_id)
        if client is None:
            return
        await handle_incoming_message(db, client, from_number, text)
