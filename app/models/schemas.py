"""
Schémas Pydantic.
- MessageContext : objet passé de module en module dans le pipeline (pas stocké tel quel en DB).
- Les classes WA* : parsing minimal du payload webhook Meta (WhatsApp Cloud API).
"""
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from app.models.db_models import Client, Conversation


@dataclass
class MessageContext:
    """
    Contexte porté à travers tout le pipeline de traitement d'un message entrant.
    Chaque module Palier peut lire/écrire dessus ; le premier module qui pose
    `reply` arrête la chaîne (voir services/dispatcher.py).
    """
    client: Client
    conversation: Conversation
    from_number: str
    text: str

    # Résultat de la classification NLU (Gemini), calculé une seule fois par message
    intent: str | None = None
    intent_confidence: float = 0.0

    # Sortie produite par le module qui a traité le message
    reply: str | None = None
    needs_handoff: bool = False

    # Espace libre pour les modules (ex: liste de créneaux proposés au Palier 3)
    scratch: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Parsing du webhook Meta (structure officielle WhatsApp Cloud API)
# ---------------------------------------------------------------------------

class WAWebhookPayload(BaseModel):
    """Modèle volontairement permissif : on ne valide que ce dont on a besoin."""
    object: str
    entry: list[dict[str, Any]] = []

    def extract_messages(self) -> list[dict[str, Any]]:
        """
        Aplati la structure imbriquée de Meta et ne garde que les messages texte entrants.
        Retourne une liste de dicts : {phone_number_id, from, text}
        """
        results = []
        for entry in self.entry:
            for change in entry.get("changes", []):
                value = change.get("value", {})
                phone_number_id = value.get("metadata", {}).get("phone_number_id")
                for msg in value.get("messages", []):
                    if msg.get("type") == "text":
                        results.append({
                            "phone_number_id": phone_number_id,
                            "from": msg["from"],
                            "text": msg["text"]["body"],
                        })
        return results
