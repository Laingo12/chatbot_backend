"""
Dispatcher = cœur de l'architecture modulaire.
Construit la chaîne de modules actifs selon le plan du client, puis délègue
au premier module qui accepte de traiter le message (le plus spécifique
d'abord : Palier 3 avant Palier 2 avant Palier 1, qui sert de filet de sécurité).

Ajouter un Palier 4 ne nécessite de modifier QUE la fonction `_build_pipeline`.
"""
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations import gemini_client, meta_client
from app.models.db_models import Client, Conversation, Message, Plan
from app.models.schemas import MessageContext
from app.paliers.base import PalierModule
from app.paliers.palier1_repondeur import Palier1Repondeur
from app.paliers.palier2_leads import Palier2Leads
from app.paliers.palier3_rdv import Palier3RDV

logger = logging.getLogger(__name__)

# Instances uniques (stateless) des modules, réutilisées pour tous les clients
_PALIER1 = Palier1Repondeur()
_PALIER2 = Palier2Leads()
_PALIER3 = Palier3RDV()


def _build_pipeline(plan: Plan) -> list[PalierModule]:
    """
    Retourne les modules actifs pour ce plan, du plus spécifique au plus
    générique. Palier 1 est TOUJOURS inclus en dernier (filet de sécurité) —
    c'est ce qui matérialise "chaque palier inclut le(s) précédent(s)".
    """
    pipeline: list[PalierModule] = []
    if plan == Plan.P3:
        pipeline.append(_PALIER3)
    if plan in (Plan.P2, Plan.P3):
        pipeline.append(_PALIER2)
    pipeline.append(_PALIER1)
    return pipeline


async def _get_or_create_conversation(db: AsyncSession, client: Client, from_number: str) -> Conversation:
    result = await db.execute(
        select(Conversation).where(Conversation.client_id == client.id, Conversation.contact_phone == from_number)
    )
    conversation = result.scalar_one_or_none()
    if conversation is None:
        conversation = Conversation(client_id=client.id, contact_phone=from_number)
        db.add(conversation)
        await db.flush()
    return conversation


async def handle_incoming_message(db: AsyncSession, client: Client, from_number: str, text: str) -> None:
    """
    Point d'entrée unique appelé par le webhook pour chaque message reçu.
    Gère : chargement du contexte -> NLU -> routage palier -> envoi de la réponse.
    """
    conversation = await _get_or_create_conversation(db, client, from_number)

    ctx = MessageContext(client=client, conversation=conversation, from_number=from_number, text=text)
    db.add(Message(conversation_id=conversation.id, role="user", content=text))

    # La classification n'a besoin d'être faite que si on ne suit pas déjà un flux en cours
    # (évite un appel Gemini inutile quand on attend juste "1", "2", "3" pour un créneau par ex.)
    if conversation.state.value == "idle":
        ctx.intent, ctx.intent_confidence = await gemini_client.classify_intent(text)
        logger.info("Intent détecté: %s (%.2f) pour client=%s", ctx.intent, ctx.intent_confidence, client.id)

    pipeline = _build_pipeline(client.plan)
    for module in pipeline:
        if await module.can_handle(ctx):
            logger.info("Module %s prend en charge le message (client=%s)", module.code, client.id)
            await module.handle(ctx)
            break

    # Persistance des effets de bord produits par les modules (lead / rdv créés)
    if "new_lead" in ctx.scratch:
        db.add(ctx.scratch["new_lead"])
    if "new_appointment" in ctx.scratch:
        db.add(ctx.scratch["new_appointment"])
    if ctx.reply:
        db.add(Message(conversation_id=conversation.id, role="bot", content=ctx.reply))
    await db.commit()

    if ctx.reply:
        await meta_client.send_text_message(
            phone_number_id=client.whatsapp_phone_number_id,
            access_token=client.whatsapp_access_token,
            to=from_number,
            body=ctx.reply,
        )
