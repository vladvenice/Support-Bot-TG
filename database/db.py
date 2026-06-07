"""
Модуль работы с MySQL базой данных.
"""
import aiomysql
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class Database:
    def __init__(self):
        self.pool: Optional[aiomysql.Pool] = None

    async def connect(self, host: str, port: int, user: str,
                      password: str, db: str):
        """Создание пула соединений."""
        self.pool = await aiomysql.create_pool(
            host=host,
            port=port,
            user=user,
            password=password,
            db=db,
            charset="utf8mb4",
            autocommit=True,
            minsize=2,
            maxsize=10,
        )
        logger.info("Подключение к MySQL установлено.")
        await self._create_tables()

    async def disconnect(self):
        if self.pool:
            self.pool.close()
            await self.pool.wait_closed()
            logger.info("Соединение с MySQL закрыто.")

    async def _create_tables(self):
        """Создание всех таблиц при первом запуске."""
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                # Пользователи
                await cur.execute("""
                    CREATE TABLE IF NOT EXISTS users (
                        id          BIGINT PRIMARY KEY,
                        username    VARCHAR(64),
                        full_name   VARCHAR(128) NOT NULL,
                        phone       VARCHAR(20),
                        is_banned   TINYINT(1) DEFAULT 0,
                        created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
                        updated_at  DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
                """)

                # Категории вопросов
                await cur.execute("""
                    CREATE TABLE IF NOT EXISTS categories (
                        id          INT AUTO_INCREMENT PRIMARY KEY,
                        name        VARCHAR(128) NOT NULL,
                        emoji       VARCHAR(8) DEFAULT '📁',
                        sort_order  INT DEFAULT 0,
                        is_active   TINYINT(1) DEFAULT 1
                    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
                """)

                # FAQ — часто задаваемые вопросы
                await cur.execute("""
                    CREATE TABLE IF NOT EXISTS faq (
                        id          INT AUTO_INCREMENT PRIMARY KEY,
                        category_id INT,
                        question    TEXT NOT NULL,
                        answer      TEXT NOT NULL,
                        is_active   TINYINT(1) DEFAULT 1,
                        views       INT DEFAULT 0,
                        created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (category_id) REFERENCES categories(id)
                            ON DELETE SET NULL
                    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
                """)

                # Тикеты (обращения клиентов)
                await cur.execute("""
                    CREATE TABLE IF NOT EXISTS tickets (
                        id          INT AUTO_INCREMENT PRIMARY KEY,
                        user_id     BIGINT NOT NULL,
                        subject     VARCHAR(255),
                        status      ENUM('open','in_progress','closed') DEFAULT 'open',
                        created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
                        updated_at  DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        closed_at   DATETIME,
                        FOREIGN KEY (user_id) REFERENCES users(id)
                    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
                """)

                # Сообщения внутри тикета
                await cur.execute("""
                    CREATE TABLE IF NOT EXISTS messages (
                        id          INT AUTO_INCREMENT PRIMARY KEY,
                        ticket_id   INT NOT NULL,
                        sender_id   BIGINT NOT NULL,
                        is_admin    TINYINT(1) DEFAULT 0,
                        text        TEXT NOT NULL,
                        created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (ticket_id) REFERENCES tickets(id)
                    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
                """)

                # Оценки качества ответов
                await cur.execute("""
                    CREATE TABLE IF NOT EXISTS ratings (
                        id          INT AUTO_INCREMENT PRIMARY KEY,
                        ticket_id   INT NOT NULL UNIQUE,
                        user_id     BIGINT NOT NULL,
                        score       TINYINT NOT NULL COMMENT '1-5',
                        comment     TEXT,
                        created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (ticket_id) REFERENCES tickets(id)
                    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
                """)

                await self._seed_default_data(cur)

    async def _seed_default_data(self, cur):
        """Заполнение таблиц начальными данными."""
        await cur.execute("SELECT COUNT(*) FROM categories")
        (count,) = await cur.fetchone()
        if count > 0:
            return

        categories = [
            ("Заказы и доставка", "🚚", 1),
            ("Оплата и возврат",  "💳", 2),
            ("Технические вопросы", "🔧", 3),
            ("Общие вопросы",    "💬", 4),
        ]
        await cur.executemany(
            "INSERT INTO categories (name, emoji, sort_order) VALUES (%s, %s, %s)",
            categories
        )

        faqs = [
            (1, "Как отследить мой заказ?",
             "Вы получите трек-номер на e-mail после отправки. "
             "Отследить заказ можно на сайте службы доставки или в личном кабинете."),
            (1, "Сколько времени занимает доставка?",
             "Стандартная доставка: 3–7 рабочих дней.\n"
             "Экспресс-доставка: 1–2 рабочих дня.\n"
             "Самовывоз: доступен в день заказа."),
            (2, "Как вернуть товар?",
             "Для возврата товара:\n"
             "1. Свяжитесь с поддержкой в течение 14 дней после получения.\n"
             "2. Укажите номер заказа и причину возврата.\n"
             "3. Мы пришлём инструкцию по отправке обратно."),
            (2, "Когда придут деньги после возврата?",
             "После получения и проверки товара деньги возвращаются в течение 5–10 рабочих дней "
             "на тот же способ оплаты."),
            (3, "Не могу войти в личный кабинет",
             "Попробуйте следующее:\n"
             "1. Сбросьте пароль через «Забыли пароль?».\n"
             "2. Очистите кэш браузера.\n"
             "3. Если проблема осталась — напишите нам, мы поможем."),
            (4, "Как с вами связаться?",
             "Вы можете связаться с нами:\n"
             "• Через этого бота — нажмите «Написать оператору»\n"
             "• Email: support@example.com\n"
             "• Телефон: +7 (800) 000-00-00 (пн–пт, 9:00–18:00)"),
        ]
        await cur.executemany(
            "INSERT INTO faq (category_id, question, answer) VALUES (%s, %s, %s)",
            faqs
        )

    # ─── USERS ──────────────────────────────────────────────────────────────

    async def upsert_user(self, user_id: int, username: str, full_name: str):
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("""
                    INSERT INTO users (id, username, full_name)
                    VALUES (%s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        username  = VALUES(username),
                        full_name = VALUES(full_name)
                """, (user_id, username, full_name))

    async def get_user(self, user_id: int):
        async with self.pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("SELECT * FROM users WHERE id = %s", (user_id,))
                return await cur.fetchone()

    async def is_banned(self, user_id: int) -> bool:
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT is_banned FROM users WHERE id = %s", (user_id,))
                row = await cur.fetchone()
                return bool(row and row[0])

    async def set_ban(self, user_id: int, banned: bool):
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "UPDATE users SET is_banned = %s WHERE id = %s",
                    (int(banned), user_id))

    async def get_all_users(self):
        async with self.pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM users ORDER BY created_at DESC")
                return await cur.fetchall()

    # ─── CATEGORIES & FAQ ───────────────────────────────────────────────────

    async def get_categories(self):
        async with self.pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM categories WHERE is_active=1 ORDER BY sort_order")
                return await cur.fetchall()

    async def get_faqs_by_category(self, category_id: int):
        async with self.pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM faq WHERE category_id=%s AND is_active=1",
                    (category_id,))
                return await cur.fetchall()

    async def get_faq(self, faq_id: int):
        async with self.pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("SELECT * FROM faq WHERE id=%s", (faq_id,))
                row = await cur.fetchone()
                if row:
                    await cur.execute(
                        "UPDATE faq SET views=views+1 WHERE id=%s", (faq_id,))
                return row

    async def search_faq(self, query: str):
        async with self.pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                like = f"%{query}%"
                await cur.execute("""
                    SELECT f.*, c.name AS category_name, c.emoji
                    FROM faq f
                    LEFT JOIN categories c ON f.category_id = c.id
                    WHERE f.is_active=1
                      AND (f.question LIKE %s OR f.answer LIKE %s)
                    LIMIT 5
                """, (like, like))
                return await cur.fetchall()

    async def add_faq(self, category_id: int, question: str, answer: str):
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "INSERT INTO faq (category_id, question, answer) VALUES (%s,%s,%s)",
                    (category_id, question, answer))
                return cur.lastrowid

    # ─── TICKETS ────────────────────────────────────────────────────────────

    async def create_ticket(self, user_id: int, subject: str) -> int:
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "INSERT INTO tickets (user_id, subject) VALUES (%s, %s)",
                    (user_id, subject))
                return cur.lastrowid

    async def get_ticket(self, ticket_id: int):
        async with self.pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("""
                    SELECT t.*, u.full_name, u.username
                    FROM tickets t
                    JOIN users u ON t.user_id = u.id
                    WHERE t.id = %s
                """, (ticket_id,))
                return await cur.fetchone()

    async def get_open_ticket(self, user_id: int):
        """Открытый или в работе тикет пользователя."""
        async with self.pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("""
                    SELECT * FROM tickets
                    WHERE user_id=%s AND status IN ('open','in_progress')
                    ORDER BY created_at DESC LIMIT 1
                """, (user_id,))
                return await cur.fetchone()

    async def get_user_tickets(self, user_id: int):
        async with self.pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("""
                    SELECT * FROM tickets WHERE user_id=%s
                    ORDER BY created_at DESC LIMIT 10
                """, (user_id,))
                return await cur.fetchall()

    async def get_all_open_tickets(self):
        async with self.pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("""
                    SELECT t.*, u.full_name, u.username
                    FROM tickets t
                    JOIN users u ON t.user_id = u.id
                    WHERE t.status IN ('open','in_progress')
                    ORDER BY t.created_at ASC
                """)
                return await cur.fetchall()

    async def update_ticket_status(self, ticket_id: int, status: str):
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                if status == "closed":
                    await cur.execute("""
                        UPDATE tickets SET status=%s, closed_at=NOW()
                        WHERE id=%s
                    """, (status, ticket_id))
                else:
                    await cur.execute(
                        "UPDATE tickets SET status=%s WHERE id=%s",
                        (status, ticket_id))

    # ─── MESSAGES ───────────────────────────────────────────────────────────

    async def add_message(self, ticket_id: int, sender_id: int,
                          text: str, is_admin: bool = False):
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("""
                    INSERT INTO messages (ticket_id, sender_id, is_admin, text)
                    VALUES (%s, %s, %s, %s)
                """, (ticket_id, sender_id, int(is_admin), text))
                return cur.lastrowid

    async def get_ticket_messages(self, ticket_id: int):
        async with self.pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("""
                    SELECT * FROM messages WHERE ticket_id=%s
                    ORDER BY created_at ASC
                """, (ticket_id,))
                return await cur.fetchall()

    # ─── RATINGS ────────────────────────────────────────────────────────────

    async def add_rating(self, ticket_id: int, user_id: int,
                         score: int, comment: str = None):
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("""
                    INSERT INTO ratings (ticket_id, user_id, score, comment)
                    VALUES (%s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE score=VALUES(score), comment=VALUES(comment)
                """, (ticket_id, user_id, score, comment))

    async def get_stats(self):
        async with self.pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("""
                    SELECT
                        (SELECT COUNT(*) FROM users) AS total_users,
                        (SELECT COUNT(*) FROM tickets) AS total_tickets,
                        (SELECT COUNT(*) FROM tickets WHERE status='open') AS open_tickets,
                        (SELECT COUNT(*) FROM tickets WHERE status='closed') AS closed_tickets,
                        (SELECT ROUND(AVG(score),2) FROM ratings) AS avg_rating
                """)
                return await cur.fetchone()
