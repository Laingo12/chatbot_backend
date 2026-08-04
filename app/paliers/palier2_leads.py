"""
Palier 2 — Collecte de leads.
Actif uniquement si client.plan est P2 ou P3 (voir services/dispatcher.py).
Implémente une petite machine à états dans conversation.context_data pour
collecter nom -> téléphone -> besoin, un champ à la fois, avant export CRM.
"""
import logging

from app.integrations import crm_export
from app.models.db_models import ConversationState, Lead
from app.models.schemas import MessageContext
from app.paliers.base import PalierModule

logger = logging.getLogger(__name__)

FIELD_ORDER = ["nom", "telephone", "besoin"]
FIELD_QUESTIONS = {
    "nom": "Avec plaisir ! Quel est votre nom ?",
    "telephone": "Merci {nom} ! Quel est le meilleur numéro pour vous recontacter ?",
    "besoin": "Parfait. En quelques mots, quel est votre besoin ?",
}


class Palier2Leads(PalierModule):
    code = "p2"

    async def can_handle(self, ctx: MessageContext) -> bool:
        deja_en_cours = ctx.conversation.state == ConversationState.COLLECTING_LEAD
        veut_etre_recontacte = ctx.intent == "demande_devis"
        return deja_en_cours or veut_etre_recontacte

    async def handle(self, ctx: MessageContext) -> None:
        if ctx.conversation.state != ConversationState.COLLECTING_LEAD:
            self._start_collection(ctx)
            return
        await self._continue_collection(ctx)

    def _start_collection(self, ctx: MessageContext) -> None:
        ctx.conversation.state = ConversationState.COLLECTING_LEAD
        ctx.conversation.context_data = {"champs": {}}
        ctx.reply = FIELD_QUESTIONS["nom"]

    async def _continue_collection(self, ctx: MessageContext) -> None:
        champs: dict = ctx.conversation.context_data.get("champs", {})
        prochain_champ_manquant = next((f for f in FIELD_ORDER if f not in champs), None)

        if prochain_champ_manquant is None:
            # Ne devrait pas arriver, mais on ferme proprement le flux par sécurité
            ctx.conversation.state = ConversationState.IDLE
            ctx.reply = "Merci, votre demande est bien enregistrée !"
            return

        champs[prochain_champ_manquant] = ctx.text.strip()
        ctx.conversation.context_data["champs"] = champs

        prochain_champ = next((f for f in FIELD_ORDER if f not in champs), None)

        if prochain_champ is not None:
            ctx.reply = FIELD_QUESTIONS[prochain_champ].format(nom=champs.get("nom", ""))
            return

        # Tous les champs sont collectés -> on enregistre le lead et on exporte
        lead = Lead(
            client_id=ctx.client.id,
            contact_phone=ctx.from_number,
            nom=champs["nom"],
            besoin=champs["besoin"],
        )
        ctx.scratch["new_lead"] = lead  # récupéré et committé par le Dispatcher (accès DB)

        exported = await crm_export.export_lead(ctx.client.crm_webhook_url, lead)
        lead.exported_to_crm = exported

        ctx.conversation.state = ConversationState.IDLE
        ctx.conversation.context_data = {}
        ctx.reply = (
            f"Merci {champs['nom']} ! Votre demande a bien été enregistrée, "
            "un membre de notre équipe vous recontacte très vite. ✅"
        )
