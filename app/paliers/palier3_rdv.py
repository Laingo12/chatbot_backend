"""
Palier 3 — Prise de RDV.
Actif uniquement si client.plan == P3. Propose des créneaux Google Calendar,
réserve celui choisi, puis déclenche une notification (le canal réel — WhatsApp
template / email / SMS — est envoyé par le Dispatcher après confirmation).
"""
import logging
from datetime import datetime

from app.integrations import calendar_client
from app.models.db_models import Appointment, ConversationState
from app.models.schemas import MessageContext
from app.paliers.base import PalierModule

logger = logging.getLogger(__name__)


class Palier3RDV(PalierModule):
    code = "p3"

    async def can_handle(self, ctx: MessageContext) -> bool:
        deja_en_cours = ctx.conversation.state == ConversationState.BOOKING_RDV
        veut_un_rdv = ctx.intent == "prise_rdv"
        return deja_en_cours or veut_un_rdv

    async def handle(self, ctx: MessageContext) -> None:
        if ctx.conversation.state != ConversationState.BOOKING_RDV:
            self._propose_slots(ctx)
            return
        await self._handle_slot_choice(ctx)

    def _propose_slots(self, ctx: MessageContext) -> None:
        if not ctx.client.google_calendar_id:
            ctx.reply = "La prise de rendez-vous en ligne n'est pas encore configurée, un humain va vous répondre."
            ctx.needs_handoff = True
            return

        slots = calendar_client.get_available_slots(
            calendar_id=ctx.client.google_calendar_id,
            duration_minutes=ctx.client.rdv_duration_minutes,
        )
        if not slots:
            ctx.reply = "Je ne trouve pas de créneau disponible dans les prochains jours, un humain va vous recontacter."
            ctx.needs_handoff = True
            return

        ctx.conversation.state = ConversationState.BOOKING_RDV
        ctx.conversation.context_data = {"slots": [s.isoformat() for s in slots]}

        lignes = [f"{i + 1}. {s.strftime('%A %d/%m à %H:%M')}" for i, s in enumerate(slots)]
        ctx.reply = "Voici les prochains créneaux disponibles, répondez avec le numéro de votre choix :\n" + "\n".join(lignes)

    async def _handle_slot_choice(self, ctx: MessageContext) -> None:
        slots_iso: list[str] = ctx.conversation.context_data.get("slots", [])
        choix = ctx.text.strip()

        if not choix.isdigit() or not (1 <= int(choix) <= len(slots_iso)):
            ctx.reply = "Merci de répondre avec le numéro du créneau souhaité (ex: 1)."
            return

        start_time = datetime.fromisoformat(slots_iso[int(choix) - 1])
        event_id = calendar_client.book_slot(
            calendar_id=ctx.client.google_calendar_id,
            start_time=start_time,
            duration_minutes=ctx.client.rdv_duration_minutes,
            summary=f"RDV — {ctx.from_number}",
            description="Réservé automatiquement via BotConnect",
        )

        appointment = Appointment(
            client_id=ctx.client.id,
            contact_phone=ctx.from_number,
            google_event_id=event_id,
            start_time=start_time,
        )
        ctx.scratch["new_appointment"] = appointment  # committé par le Dispatcher

        ctx.conversation.state = ConversationState.IDLE
        ctx.conversation.context_data = {}
        ctx.reply = f"C'est confirmé ✅ Rendez-vous le {start_time.strftime('%A %d/%m à %H:%M')}. À très vite !"
