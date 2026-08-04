# BotConnect — Backend FastAPI modulaire

Backend pour la SaaS chatbot WhatsApp/Messenger d'OUT-SOL, structuré en modules
Palier indépendants (P1 Répondeur, P2 Leads, P3 RDV), avec Gemini pour le NLU
et la génération de réponses.

## Architecture

```
app/
├── main.py                     Point d'entrée FastAPI
├── core/
│   ├── config.py                Paramètres (variables d'environnement)
│   └── database.py               Connexion SQLAlchemy async
├── models/
│   ├── db_models.py              Client, Conversation, Message, Lead, Appointment
│   └── schemas.py                 MessageContext (pipeline) + parsing webhook Meta
├── integrations/
│   ├── meta_client.py             Envoi de messages WhatsApp (Graph API)
│   ├── gemini_client.py           NLU (intention) + génération de réponse
│   ├── calendar_client.py         Créneaux + réservation Google Calendar
│   └── crm_export.py              Export d'un lead vers CRM/Google Sheet
├── paliers/
│   ├── base.py                    Interface PalierModule (can_handle / handle)
│   ├── palier1_repondeur.py       Toujours actif — FAQ + handoff
│   ├── palier2_leads.py           Actif si plan >= P2 — formulaire conversationnel
│   └── palier3_rdv.py             Actif si plan == P3 — Google Calendar
├── services/
│   └── dispatcher.py              Construit le pipeline selon le plan, orchestre tout
└── api/
    ├── webhook.py                  GET verify + POST réception messages Meta
    └── dashboard.py                 Endpoints REST pour le tableau de bord client
```

## Principe de modularité

Chaque palier implémente l'interface `PalierModule` (`can_handle`, `handle`) et
ignore tout des autres. Le `Dispatcher` construit la chaîne active selon
`client.plan` :

- **P1** → `[Palier1]`
- **P2** → `[Palier2, Palier1]`
- **P3** → `[Palier3, Palier2, Palier1]`

Le premier module dont `can_handle()` répond `True` traite le message ; Palier 1
est toujours en bout de chaîne comme filet de sécurité (FAQ générique / handoff).

Ajouter un Palier 4 : créer une classe héritant de `PalierModule`, l'ajouter dans
`_build_pipeline()`. Rien d'autre à modifier.

## Installation

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env .env   # puis remplir GEMINI_API_KEY, META_VERIFY_TOKEN, etc.
```

## Lancer en local

```bash
uvicorn app.main:app --reload
```

L'API est disponible sur `http://localhost:8000`, documentation interactive sur
`http://localhost:8000/docs`.

## Configurer le webhook Meta

1. Exposer le serveur local (ex: `ngrok http 8000`) le temps des tests.
2. Dans Meta for Developers → votre app → WhatsApp → Configuration :
   - Callback URL : `https://<votre-domaine>/webhook`
   - Verify token : la même valeur que `META_VERIFY_TOKEN` dans `.env`
3. S'abonner au champ `messages`.

## Créer un client en base (exemple rapide)

```python
from app.core.database import AsyncSessionLocal
from app.models.db_models import Client, Plan
import asyncio

async def seed():
    async with AsyncSessionLocal() as db:
        db.add(Client(
            nom="Boutique Aina",
            plan=Plan.P2,
            whatsapp_phone_number_id="1234567890",
            whatsapp_access_token="EAAG...",
            knowledge_base="Nous vendons des robes. Prix à partir de 45000 Ar. Ouvert du lundi au samedi, 8h-17h.",
            crm_webhook_url="https://hooks.zapier.com/...",
        ))
        await db.commit()

asyncio.run(seed())
```

## Notes de production

- Remplacer `init_db()` (create_all) par des migrations **Alembic**.
- `DATABASE_URL` → PostgreSQL (`postgresql+asyncpg://...`).
- Restreindre `CORSMiddleware` au(x) domaine(s) réel(s) du dashboard.
- Ajouter la vérification de signature `X-Hub-Signature-256` sur le webhook
  (avec `META_APP_SECRET`) avant la mise en production.
- `client_id` sur les routes `/api/clients/{client_id}/...` doit venir d'une
  authentification (JWT), pas d'un paramètre libre dans l'URL.
