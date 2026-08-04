"""
Contrat commun à tous les modules Palier.
C'est ce qui rend l'architecture "modulaire" : le Dispatcher ne connaît que
cette interface, jamais les détails d'implémentation de chaque palier.
Ajouter un futur Palier 4 = créer une nouvelle classe qui hérite de PalierModule,
l'enregistrer dans le Dispatcher — rien d'autre à toucher.
"""
from abc import ABC, abstractmethod

from app.models.schemas import MessageContext


class PalierModule(ABC):
    """Un module = une brique fonctionnelle (Répondeur / Leads / RDV)."""

    #: Identifiant court utilisé dans les logs et le plan du client ("p1", "p2", "p3")
    code: str = "base"

    @abstractmethod
    async def can_handle(self, ctx: MessageContext) -> bool:
        """
        Le module doit-il traiter ce message ?
        Vérifie soit un état de conversation en cours (ex: formulaire lead à
        moitié rempli), soit l'intention détectée par le NLU.
        """
        raise NotImplementedError

    @abstractmethod
    async def handle(self, ctx: MessageContext) -> None:
        """
        Traite le message et pose `ctx.reply` (et éventuellement `ctx.needs_handoff`).
        Ne retourne rien : le module modifie le contexte en place.
        """
        raise NotImplementedError
