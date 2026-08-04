"""
Modèles ORM. Un Client correspond à une PME abonnée (locataire multi-tenant).
Son champ `plan` (p1 / p2 / p3) détermine quels modules Palier sont actifs
pour lui — voir app/paliers/base.py et app/services/dispatcher.py.
"""
from datetime import datetime
from enum import Enum

from sqlalchemy import JSON, DateTime, Enum as SAEnum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Plan(str, Enum):
    P1 = "p1"
    P2 = "p2"
    P3 = "p3"


class ConversationState(str, Enum):
    IDLE = "idle"
    COLLECTING_LEAD = "collecting_lead"
    BOOKING_RDV = "booking_rdv"


class Client(Base):
    """Une PME cliente de la plateforme (multi-tenant)."""
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(primary_key=True)
    nom: Mapped[str] = mapped_column(String(200))
    plan: Mapped[Plan] = mapped_column(SAEnum(Plan), default=Plan.P1)

    # Identifiants Meta (récupérés via Embedded Signup)
    whatsapp_phone_number_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    whatsapp_access_token: Mapped[str] = mapped_column(Text)

    # Base de connaissances brute (FAQ, catalogue, prix, horaires) utilisée par le Palier 1
    knowledge_base: Mapped[str] = mapped_column(Text, default="")

    # Config Palier 2 (URL webhook vers le CRM / Google Sheet du client)
    crm_webhook_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Config Palier 3 (id du calendrier Google, durée des créneaux en minutes...)
    google_calendar_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    rdv_duration_minutes: Mapped[int] = mapped_column(default=30)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    conversations: Mapped[list["Conversation"]] = relationship(back_populates="client")
    leads: Mapped[list["Lead"]] = relationship(back_populates="client")


class Conversation(Base):
    """Fil de discussion avec un contact WhatsApp donné, pour un client donné."""
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    contact_phone: Mapped[str] = mapped_column(String(32), index=True)

    state: Mapped[ConversationState] = mapped_column(SAEnum(ConversationState), default=ConversationState.IDLE)
    # Données temporaires du flux en cours (ex: champs du formulaire lead déjà collectés)
    context_data: Mapped[dict] = mapped_column(JSON, default=dict)

    needs_handoff: Mapped[bool] = mapped_column(default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    client: Mapped["Client"] = relationship(back_populates="conversations")
    messages: Mapped[list["Message"]] = relationship(back_populates="conversation")


class Message(Base):
    """Historique brut des messages (utilisé comme mémoire courte pour le prompt Gemini)."""
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"))
    role: Mapped[str] = mapped_column(String(16))  # "user" | "bot"
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")


class Lead(Base):
    """Lead capturé par le Palier 2 (formulaire conversationnel)."""
    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    contact_phone: Mapped[str] = mapped_column(String(32))
    nom: Mapped[str] = mapped_column(String(200))
    besoin: Mapped[str] = mapped_column(Text)
    exported_to_crm: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    client: Mapped["Client"] = relationship(back_populates="leads")


class Appointment(Base):
    """Rendez-vous confirmé par le Palier 3."""
    __tablename__ = "appointments"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    contact_phone: Mapped[str] = mapped_column(String(32))
    google_event_id: Mapped[str] = mapped_column(String(255))
    start_time: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(32), default="confirmé")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
