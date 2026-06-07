-- ============================================================
-- Схема базы данных для бота поддержки клиентов
-- MySQL 8.0+
-- ============================================================

CREATE DATABASE IF NOT EXISTS support_bot
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE support_bot;

-- Пользователи
CREATE TABLE IF NOT EXISTS users (
    id          BIGINT PRIMARY KEY COMMENT 'Telegram user_id',
    username    VARCHAR(64),
    full_name   VARCHAR(128) NOT NULL,
    phone       VARCHAR(20),
    is_banned   TINYINT(1) DEFAULT 0,
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- Категории FAQ
CREATE TABLE IF NOT EXISTS categories (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(128) NOT NULL,
    emoji       VARCHAR(8) DEFAULT '📁',
    sort_order  INT DEFAULT 0,
    is_active   TINYINT(1) DEFAULT 1
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- Вопросы и ответы (FAQ)
CREATE TABLE IF NOT EXISTS faq (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    category_id INT,
    question    TEXT NOT NULL,
    answer      TEXT NOT NULL,
    is_active   TINYINT(1) DEFAULT 1,
    views       INT DEFAULT 0,
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- Тикеты обращений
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

-- Сообщения в тикете
CREATE TABLE IF NOT EXISTS messages (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    ticket_id   INT NOT NULL,
    sender_id   BIGINT NOT NULL,
    is_admin    TINYINT(1) DEFAULT 0,
    text        TEXT NOT NULL,
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (ticket_id) REFERENCES tickets(id)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- Оценки качества поддержки
CREATE TABLE IF NOT EXISTS ratings (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    ticket_id   INT NOT NULL UNIQUE,
    user_id     BIGINT NOT NULL,
    score       TINYINT NOT NULL COMMENT '1-5',
    comment     TEXT,
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (ticket_id) REFERENCES tickets(id)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- ── Полезные представления ──────────────────────────────────────────────────

CREATE OR REPLACE VIEW v_open_tickets AS
SELECT
    t.id,
    t.subject,
    t.status,
    t.created_at,
    u.full_name,
    u.username,
    COUNT(m.id) AS message_count
FROM tickets t
JOIN users u ON t.user_id = u.id
LEFT JOIN messages m ON m.ticket_id = t.id
WHERE t.status IN ('open', 'in_progress')
GROUP BY t.id
ORDER BY t.created_at;

CREATE OR REPLACE VIEW v_stats AS
SELECT
    (SELECT COUNT(*) FROM users)                           AS total_users,
    (SELECT COUNT(*) FROM tickets)                         AS total_tickets,
    (SELECT COUNT(*) FROM tickets WHERE status='open')     AS open_tickets,
    (SELECT COUNT(*) FROM tickets WHERE status='closed')   AS closed_tickets,
    (SELECT ROUND(AVG(score), 2) FROM ratings)             AS avg_rating;
