"""
Wrapper autour de l'API Gemini (google-generativeai).
Deux usages distincts :
  1. classify_intent()  -> NLU : détecte ce que veut le client (utilisé par le Dispatcher)
  2. answer_from_kb()   -> Génération de réponse ancrée sur la base de connaissances (Palier 1)
"""
import json
import logging

from google import genai

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

_client = genai.Client(api_key=settings.GEMINI_API_KEY)

INTENTS = ["salutation", "question_produit", "demande_devis", "prise_rdv", "autre"]

_INTENT_PROMPT = """Tu es un classifieur d'intention pour un chatbot commercial WhatsApp/Messenger.
Message du client : "{text}"

Classe ce message dans une seule de ces catégories :
- salutation : bonjour, salut, etc.
- question_produit : question sur un produit, un prix, un horaire, une FAQ
- demande_devis : le client veut être recontacté / laisser ses coordonnées
- prise_rdv : le client veut fixer un rendez-vous
- autre : rien de ce qui précède

Réponds STRICTEMENT en JSON, sans texte autour :
{{"intent": "<categorie>", "confidence": <nombre entre 0 et 1>}}
"""

_KB_ANSWER_PROMPT = """Tu es l'assistant WhatsApp de l'entreprise "{client_name}".
Réponds UNIQUEMENT à partir des informations ci-dessous (base de connaissances).
Si l'information n'y figure pas, dis que tu n'es pas sûr et propose de transférer
à un humain. Réponds en 1 à 3 phrases, ton chaleureux, français simple.

=== BASE DE CONNAISSANCES ===
{knowledge_base}
=== FIN BASE DE CONNAISSANCES ===

Question du client : "{question}"

Réponds aussi en JSON strict, sans texte autour :
{{"answer": "<ta réponse>", "confidence": <nombre entre 0 et 1 indiquant si la base de connaissances couvrait bien la question>}}
"""


def _parse_json_response(raw_text: str) -> dict:
    """Gemini répond parfois avec des ```json ... ``` autour du JSON — on nettoie avant de parser."""
    cleaned = raw_text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(cleaned)


async def classify_intent(text: str) -> tuple[str, float]:
    """Retourne (intent, confidence). En cas d'erreur API, retombe sur ('autre', 0.0)."""
    try:
        response = await _client.aio.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=_INTENT_PROMPT.format(text=text),
        )
        data = _parse_json_response(response.text)
        intent = data.get("intent", "autre")
        confidence = float(data.get("confidence", 0.0))
        if intent not in INTENTS:
            intent = "autre"
        return intent, confidence
    except Exception:
        logger.exception("Erreur lors de la classification d'intention Gemini")
        return "autre", 0.0


async def answer_from_kb(client_name: str, knowledge_base: str, question: str) -> tuple[str, float]:
    """Retourne (réponse, confiance). Utilisé par le Palier 1 pour répondre depuis la base de connaissances."""
    try:
        prompt = _KB_ANSWER_PROMPT.format(
            client_name=client_name, knowledge_base=knowledge_base or "(vide)", question=question
        )
        response = await _client.aio.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
        )
        data = _parse_json_response(response.text)
        return data.get("answer", ""), float(data.get("confidence", 0.0))
    except Exception:
        logger.exception("Erreur lors de la génération de réponse Gemini")
        return "", 0.0
