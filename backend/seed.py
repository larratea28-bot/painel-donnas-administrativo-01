"""Idempotent user seeding + concursos seed data + startup migrations."""
import uuid
from datetime import datetime, timezone

from core import (
    db, logger, hash_password, verify_password,
    ADMIN_USERNAME, ADMIN_PASSWORD,
    ADMIN2_USERNAME, ADMIN2_PASSWORD,
    ADMIN3_USERNAME, ADMIN3_PASSWORD, ADMIN3_MODULE,
)
from telegram_service import telegram_doc_id


async def seed_user(username: str, password: str, module: str = "vault"):
    existing = await db.users.find_one({"username": username})
    if existing is None:
        await db.users.insert_one({
            "username": username,
            "password_hash": hash_password(password),
            "module": module,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        logger.info(f"user '{username}' seeded (module={module})")
    else:
        updates = {}
        if not verify_password(password, existing["password_hash"]):
            updates["password_hash"] = hash_password(password)
        if existing.get("module") != module:
            updates["module"] = module
        if updates:
            await db.users.update_one({"username": username}, {"$set": updates})
            logger.info(f"user '{username}' updated from .env ({list(updates.keys())})")


# Seed list — only inserted if user has no concursos yet
CONCURSOS_SEED = [
    ("Assembleia Legislativa do Ceará (ALECE)", "CE", "2026-06-13", True),
    ("Prefeitura de Barcarena", "PA", "2026-06-30", False),
    ("IBGE", "Nacional", "2026-07-01", True),
    ("PND - Programa Nacional de Desenvolvimento", "Nacional", "2026-07-03", True),
    ("Prefeitura de Araguaína", "TO", "2026-07-06", False),
    ("Prefeitura de Carolina", "MA", "2026-07-06", False),
    ("Polícia Militar (PM ES)", "ES", "2026-07-08", True),
    ("SEDES DF", "DF", "2026-07-13", False),
    ("Prefeitura de Altos", "PI", "2026-07-13", False),
    ("Prefeitura de Campina Grande", "PB", "2026-07-13", True),
    ("Polícia Militar (PM SP)", "SP", "2026-07-15", False),
    ("Residência ENARE 2026", "Nacional", "2026-07-15", True),
    ("Prefeitura de Ipatinga", "MG", "2026-07-17", False),
    ("Prefeitura de Bom Repouso", "MG", "2026-07-20", False),
    ("Prefeitura de Ubatuba", "SP", "2026-07-20", False),
    ("Corpo de Bombeiros Militar (CBM AL)", "AL", "2026-07-21", False),
    ("Prefeitura de Saquarema", "RJ", "2026-07-21", False),
    ("Polícia Militar (PM PI)", "PI", "2026-07-22", False),
    ("Prefeitura de Minaçu", "GO", "2026-07-27", False),
    ("Prefeitura de Volta Redonda", "RJ", "2026-07-27", False),
    ("Prefeitura de Paracatu", "MG", "2026-08-25", False),
    ("Secretaria de Estado de Saúde (SES AL)", "AL", "2026-08-26", False),
]


async def seed_concursos_if_empty(user_id: str):
    count = await db.concursos.count_documents({"user_id": user_id})
    if count > 0:
        return
    now = datetime.now(timezone.utc).isoformat()
    bulk = [
        {
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "name": n,
            "uf": uf,
            "deadline": dl,
            "tela_feita": tf,
            "valor": None,
            "last_daily_reminder_date": None,
            "created_at": now,
            "updated_at": now,
        }
        for (n, uf, dl, tf) in CONCURSOS_SEED
    ]
    await db.concursos.insert_many(bulk)
    logger.info(f"seeded {len(bulk)} concursos for user '{user_id}'")


async def run_startup_seed_and_migrations():
    # seed admin users idempotently
    await seed_user(ADMIN_USERNAME, ADMIN_PASSWORD, "vault")
    if ADMIN2_USERNAME and ADMIN2_PASSWORD:
        await seed_user(ADMIN2_USERNAME, ADMIN2_PASSWORD, "vault")
    if ADMIN3_USERNAME and ADMIN3_PASSWORD:
        await seed_user(ADMIN3_USERNAME, ADMIN3_PASSWORD, ADMIN3_MODULE)
        await seed_concursos_if_empty(ADMIN3_USERNAME)

    # backfill module on existing users without it
    await db.users.update_many(
        {"module": {"$exists": False}},
        {"$set": {"module": "vault"}},
    )

    await db.users.create_index("username", unique=True)
    await db.projects.create_index("created_at")
    await db.projects.create_index("user_id")
    await db.concursos.create_index("user_id")
    await db.concursos.create_index("deadline")

    # Backfill: projects without user_id belong to the original admin
    bf = await db.projects.update_many(
        {"user_id": {"$exists": False}},
        {"$set": {"user_id": ADMIN_USERNAME}},
    )
    if bf.modified_count:
        logger.info(f"backfilled {bf.modified_count} projects to user '{ADMIN_USERNAME}'")

    # Migrate legacy single Telegram doc (_id="telegram") to per-user (_id="telegram:donas")
    legacy = await db.settings.find_one({"_id": "telegram"})
    if legacy:
        new_id = telegram_doc_id(ADMIN_USERNAME)
        already = await db.settings.find_one({"_id": new_id})
        if not already:
            legacy["_id"] = new_id
            await db.settings.insert_one(legacy)
            logger.info(f"migrated legacy telegram settings to '{new_id}'")
        await db.settings.delete_one({"_id": "telegram"})
