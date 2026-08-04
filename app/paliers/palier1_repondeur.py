"""
Palier 1 — Répondeur.
Toujours actif quel que soit le plan du client (P1, P2 ou P3 l'incluent tous).
Sert de filet de sécurité : c'est le module appelé en dernier recours si aucun
palier supérieur n'a pris la main sur le message.
"""
import logging

from app.core.config import get_settings
from app.integrations import gemini_client
from app.models.schemas import MessageContext
from app.paliers.base import PalierModule

logger = logging.getLogger(__name__)
settings = get_settings()


class Palier1Repondeur(PalierModule):
    code = "p1"

    async def can_handle(self, ctx: MessageContext) -> bool:
        # Filet de sécurité : accepte toujours de traiter, en dernier recours.
        return True

    async def handle(self, ctx: MessageContext) -> None:
        answer, confidence = await gemini_client.answer_from_kb(
            client_name=ctx.client.nom,
            knowledge_base=ctx.client.knowledge_base,
            question=ctx.text,
        )

        if not answer or confidence < settings.NLU_CONFIDENCE_HANDOFF_THRESHOLD:
            logger.info(
                "Palier1: confiance faible (%.2f) pour client=%s, handoff déclenché",
                confidence, ctx.client.id,
            )
            ctx.needs_handoff = True
            ctx.conversation.needs_handoff = True
            ctx.reply = (
                "Je transmets votre question à un membre de notre équipe, "
                "qui va vous répondre dans les plus brefs délais. 🙏"
            )
            return

        ctx.reply = answer
