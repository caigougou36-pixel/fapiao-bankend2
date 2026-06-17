-- ============================================================
-- 002: 用户名密码登录支持
-- users 表加 username / password_hash；phone 改 nullable
-- （用户名密码注册的用户无手机号）
-- ============================================================

ALTER TABLE users MODIFY phone VARCHAR(20) NULL COMMENT '手机号（短信登录用；用户名密码注册的用户可为 NULL）';
ALTER TABLE users ADD COLUMN username VARCHAR(50) NULL COMMENT '用户名（用户名密码登录用）';
ALTER TABLE users ADD COLUMN password_hash VARCHAR(255) NULL COMMENT '密码哈希（bcrypt）';
CREATE UNIQUE INDEX idx_users_username ON users(username);
