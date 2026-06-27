-- =====================================================================
-- Zentro -- one-shot MySQL bootstrap (run as an admin/root user).
-- Creates the database and the application user.
-- Tables are then created automatically by the app on first start
-- (or apply database/schema_mysql.sql explicitly).
--
-- IMPORTANT: Replace 'CHANGE_ME_STRONG_PASSWORD' below with a real
-- password, then set the same password in your .env DATABASE_URL.
--
-- Run with:  mysql -u root -p < database/bootstrap_mysql.sql
-- =====================================================================

CREATE DATABASE IF NOT EXISTS zentro
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'zentro'@'localhost' IDENTIFIED BY 'CHANGE_ME_STRONG_PASSWORD';
CREATE USER IF NOT EXISTS 'zentro'@'%'         IDENTIFIED BY 'CHANGE_ME_STRONG_PASSWORD';

GRANT SELECT, INSERT, UPDATE, DELETE ON zentro.* TO 'zentro'@'localhost';
GRANT SELECT, INSERT, UPDATE, DELETE ON zentro.* TO 'zentro'@'%';

FLUSH PRIVILEGES;
