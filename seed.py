# seed.py
import asyncio
from app.core.database import AsyncSessionLocal, init_db
from app.models.db_models import Client, Plan

async def create_test_client():
    await init_db()  # Raha mbola tsy nisy tables
    async with AsyncSessionLocal() as db:
        client = Client(
            nom="Boutique Test Aina",
            plan=Plan.P1,  # Fa tsy maintsy P1, P2 na P3
            whatsapp_phone_number_id="1148156368389442",  # tsy maintsy mifanaraka amin'ny ao anaty payload WhatsApp
            whatsapp_access_token="EAAR7HixZBpnIBSPRuhl7EQZCyz7Rd4WuPM2Cj6ksExb0S12QUSwdbnTJCZA3dBUnlTu6iyZBx5oeDwiavcUqOAd3sGJB7eeFBJm5MsOxFuWqHfaZCxZAzdj5tZCE4jjCELyoDZB9QMLXWu7OgKkmtngKnZANqdsaW20jEZBHDENd3UP8Nhhq0VSqZCpejBy3IOW8W6HRfZAuP4grigirXRntrPim2H1wZCKPZCIdbPWgZB6zrRZAUZAZC02mOoyCOZAObSSuxDqmIiZBnZAjB0i85TrvfU5ZCC4UOl9oQppv6rEvL2ARtQ",  # Token tena izy avy amin'ny Meta (fa amin'ny test dia afaka mametraka "dummy")
            knowledge_base="Mivarotra akanjo izahay. Sokafana ny alatsinainy ka hatramin'ny zoma, 8 ora maraina ka hatramin'ny 5 ora hariva."
        )
        db.add(client)
        await db.commit()
        print(f"✅ Client noforonina miaraka amin'ny ID: {client.id}")

if __name__ == "__main__":
    asyncio.run(create_test_client())