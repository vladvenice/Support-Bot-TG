"""
Загрузка конфигурации из .env
"""
import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    bot_token: str
    db_host: str
    db_port: int
    db_user: str
    db_password: str
    db_name: str
    admin_ids: list[int]
    bot_name: str
    company_name: str

    @classmethod
    def from_env(cls) -> "Config":
        raw_ids = os.getenv("ADMIN_IDS", "")
        admin_ids = [int(x.strip()) for x in raw_ids.split(",") if x.strip()]
        return cls(
            bot_token=os.environ["BOT_TOKEN"],
            db_host=os.getenv("DB_HOST", "localhost"),
            db_port=int(os.getenv("DB_PORT", 3306)),
            db_user=os.getenv("DB_USER", "root"),
            db_password=os.getenv("DB_PASSWORD", ""),
            db_name=os.getenv("DB_NAME", "support_bot"),
            admin_ids=admin_ids,
            bot_name=os.getenv("BOT_NAME", "Служба поддержки"),
            company_name=os.getenv("COMPANY_NAME", "Наша компания"),
        )
