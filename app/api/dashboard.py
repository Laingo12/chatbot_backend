"""
Endpoints REST consommés par le frontend "Tableau de bord" (celui déjà maquetté
en HTML/JS). Filtrés par client_id — dans une vraie mise en prod, ce paramètre
viendrait de l'authentification du client (JWT / session), pas d'un query param.
"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.db_models import Appointment, Client, Conversation, Lead, Message

router = APIRouter(prefix="/api/clients/{client_id}", tags=["dashboard"])


class StatsOut(BaseModel):
    plan: str
    conversations_actives: int
    leads_total: int
    rdv_total: int
    handoff_en_attente: int


class LeadOut(BaseModel):
    id: int
    nom: str
    contact_phone: str
    besoin: str
    exported_to_crm: bool
    created_at: datetime


class AppointmentOut(BaseModel):
    id: int
    contact_phone: str
    start_time: datetime
    status: str


@router.get("/stats", response_model=StatsOut)
async def get_stats(client_id: int, db: AsyncSession = Depends(get_db)):
    client = await db.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Client introuvable")

    nb_conversations = (await db.execute(
        select(func.count()).select_from(Conversation).where(Conversation.client_id == client_id)
    )).scalar_one()
    nb_leads = (await db.execute(
        select(func.count()).select_from(Lead).where(Lead.client_id == client_id)
    )).scalar_one()
    nb_rdv = (await db.execute(
        select(func.count()).select_from(Appointment).where(Appointment.client_id == client_id)
    )).scalar_one()
    nb_handoff = (await db.execute(
        select(func.count()).select_from(Conversation)
        .where(Conversation.client_id == client_id, Conversation.needs_handoff.is_(True))
    )).scalar_one()

    return StatsOut(
        plan=client.plan.value,
        conversations_actives=nb_conversations,
        leads_total=nb_leads,
        rdv_total=nb_rdv,
        handoff_en_attente=nb_handoff,
    )


@router.get("/leads", response_model=list[LeadOut])
async def list_leads(client_id: int, limit: int = 20, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Lead).where(Lead.client_id == client_id).order_by(desc(Lead.created_at)).limit(limit)
    )
    return result.scalars().all()


@router.get("/appointments", response_model=list[AppointmentOut])
async def list_appointments(client_id: int, limit: int = 20, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Appointment).where(Appointment.client_id == client_id).order_by(Appointment.start_time).limit(limit)
    )
    return result.scalars().all()


@router.get("/conversations/{contact_phone}/messages")
async def get_conversation_messages(client_id: int, contact_phone: str, db: AsyncSession = Depends(get_db)):
    conv = (await db.execute(
        select(Conversation).where(Conversation.client_id == client_id, Conversation.contact_phone == contact_phone)
    )).scalar_one_or_none()
    if conv is None:
        return []
    messages = (await db.execute(
        select(Message).where(Message.conversation_id == conv.id).order_by(Message.created_at)
    )).scalars().all()
    return [{"role": m.role, "content": m.content, "created_at": m.created_at} for m in messages]
