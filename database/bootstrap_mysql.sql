-- =====================================================================
-- Zentro -- one-shot MySQL bootstrap (run as an admin/root user).
-- Creates the database and the application user that matches .env:
--   DATABASE_URL=mysql+pymysql://zentro:password@localhost:3306/zentro
-- Tables are then created automatically by the app on first start
-- (or apply database/schema_mysql.sql explicitly).
--
-- Run with:  mysql -u root -p < database/bootstrap_mysql.sql
-- =====================================================================

CREATE DATABASE IF NOT EXISTS zentro
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'zentro'@'localhost' IDENTIFIED BY 'password';
CREATE USER IF NOT EXISTS 'zentro'@'%'         IDENTIFIED BY 'password';

GRANT ALL PRIVILEGES ON zentro.* TO 'zentro'@'localhost';
GRANT ALL PRIVILEGES ON zentro.* TO 'zentro'@'%';

FLUSH PRIVILEGES;
