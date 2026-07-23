-- ============================================================
-- 登登小票后端 - 数据库初始化脚本（阶段 0a 最新 schema）
-- 数据库：MySQL 9.0
-- 字符集：utf8mb4
--
-- 业务表（tickets / trips / reimbursement_entities / duplicate_blacklist）：
--   用 deleted_at 软删除墓碑（sync 用），无 is_deleted。
-- 用户/auth 表（users / sms_codes / user_settings）：
--   保留 is_deleted（auth 模块长期依赖，零迁移）。
--
-- 已有旧库（旧 schema）请改用 scripts/migrations/001_sync_fields.sql 迁移，
-- 不要用本脚本覆盖已有数据。
-- ============================================================

-- 创建数据库（如果不存在）
CREATE DATABASE IF NOT EXISTS `dengdengxiaopiao`
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;

USE `dengdengxiaopiao`;

-- ============================================================
-- 短信验证码表（用户/auth 表，保留 is_deleted）
-- ============================================================
CREATE TABLE IF NOT EXISTS `sms_codes` (
    `id` VARCHAR(36) NOT NULL COMMENT '主键ID（UUID）',
    `user_id` VARCHAR(36) DEFAULT NULL COMMENT '用户ID（登录后回填）',
    `phone` VARCHAR(20) NOT NULL COMMENT '手机号',
    `code` VARCHAR(6) NOT NULL COMMENT '验证码',
    `expires_at` DATETIME NOT NULL COMMENT '过期时间',
    `used` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否已使用：0否 1是',
    `is_deleted` INT NOT NULL DEFAULT 0 COMMENT '软删除标记：0正常 1已删除',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_user_id` (`user_id`),
    KEY `idx_phone` (`phone`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='短信验证码表';

-- ============================================================
-- 用户表（用户/auth 表，保留 is_deleted）
-- ============================================================
CREATE TABLE IF NOT EXISTS `users` (
    `id` VARCHAR(36) NOT NULL COMMENT '主键ID（UUID）',
    `phone` VARCHAR(20) DEFAULT NULL COMMENT '手机号（短信登录用；用户名密码注册可为空）',
    `username` VARCHAR(50) DEFAULT NULL COMMENT '用户名（用户名密码登录用）',
    `password_hash` VARCHAR(255) DEFAULT NULL COMMENT '密码哈希（bcrypt）',
    `nickname` VARCHAR(50) DEFAULT NULL COMMENT '昵称',
    `avatar` VARCHAR(500) DEFAULT NULL COMMENT '头像URL',
    `wechat_openid` VARCHAR(100) DEFAULT NULL COMMENT '微信OpenID',
    `wechat_unionid` VARCHAR(100) DEFAULT NULL COMMENT '微信UnionID',
    `status` INT NOT NULL DEFAULT 1 COMMENT '状态：1正常 2禁用',
    `last_login_at` DATETIME DEFAULT NULL COMMENT '最后登录时间',
    `last_login_ip` VARCHAR(50) DEFAULT NULL COMMENT '最后登录IP',
    `is_deleted` INT NOT NULL DEFAULT 0 COMMENT '软删除标记：0正常 1已删除',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_phone` (`phone`),
    UNIQUE KEY `uk_username` (`username`),
    UNIQUE KEY `uk_wechat_openid` (`wechat_openid`),
    KEY `idx_status` (`status`),
    KEY `idx_created_at` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表';

-- ============================================================
-- 用户配置表（用户/auth 表，保留 is_deleted）
-- ============================================================
CREATE TABLE IF NOT EXISTS `user_settings` (
    `id` VARCHAR(36) NOT NULL COMMENT '主键ID（UUID）',
    `user_id` VARCHAR(36) NOT NULL COMMENT '用户ID',
    `reminder_global_enabled` TINYINT(1) NOT NULL DEFAULT 1 COMMENT '提醒总开关：0关 1开（仅控制显示，检测始终运行）',
    `reminder_type_toggles` TEXT DEFAULT NULL COMMENT '各提醒类型开关 JSON',
    `reminder_rules` TEXT DEFAULT NULL COMMENT '提醒阈值规则 JSON',
    `export_preferences` TEXT DEFAULT NULL COMMENT '导出偏好 JSON',
    `is_deleted` INT NOT NULL DEFAULT 0 COMMENT '软删除标记：0正常 1已删除',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_user_id` (`user_id`),
    KEY `idx_user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户配置表';

-- ============================================================
-- 报销主体表（业务表，deleted_at 墓碑）
-- ============================================================
CREATE TABLE IF NOT EXISTS `reimbursement_entities` (
    `id` VARCHAR(36) NOT NULL COMMENT '主键ID（UUID）',
    `user_id` VARCHAR(36) NOT NULL COMMENT '用户ID',
    `name` VARCHAR(100) NOT NULL COMMENT '主体名称',
    `entity_type` VARCHAR(50) DEFAULT NULL COMMENT '主体类型',
    `theme_color` VARCHAR(20) DEFAULT NULL COMMENT '主题色',
    `is_default` INT NOT NULL DEFAULT 0 COMMENT '是否默认：0否 1是',
    `invoice_title` VARCHAR(100) DEFAULT NULL COMMENT '开票名称',
    `tax_id` VARCHAR(50) DEFAULT NULL COMMENT '统一社会信用代码/税号',
    `register_address` VARCHAR(255) DEFAULT NULL COMMENT '注册地址',
    `register_phone` VARCHAR(50) DEFAULT NULL COMMENT '注册电话',
    `bank_name` VARCHAR(100) DEFAULT NULL COMMENT '开户银行',
    `bank_account_number` VARCHAR(50) DEFAULT NULL COMMENT '银行账号',
    `invoice_email` VARCHAR(100) DEFAULT NULL COMMENT '接收发票邮箱',
    `deleted_at` DATETIME DEFAULT NULL COMMENT '软删除时间戳（墓碑，sync 用）',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_user_id` (`user_id`),
    KEY `idx_entities_deleted_at` (`deleted_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='报销主体表';

-- ============================================================
-- 票据表（业务表，deleted_at 墓碑 + status 字符串 + images JSON）
-- ============================================================
CREATE TABLE IF NOT EXISTS `tickets` (
    `id` VARCHAR(36) NOT NULL COMMENT '主键ID（UUID）',
    `user_id` VARCHAR(36) NOT NULL COMMENT '用户ID',
    `entity_id` VARCHAR(36) DEFAULT NULL COMMENT '报销主体ID',
    `trip_id` VARCHAR(36) DEFAULT NULL COMMENT '出差行程ID',
    `invoice_number` VARCHAR(50) DEFAULT NULL COMMENT '发票号码',
    `amount` DECIMAL(12,2) NOT NULL DEFAULT 0.00 COMMENT '金额',
    `original_amount` DECIMAL(12,2) DEFAULT NULL COMMENT '原始金额',
    `expense_date` DATETIME DEFAULT NULL COMMENT '消费日期',
    `merchant_name` VARCHAR(200) DEFAULT NULL COMMENT '商户名称',
    `category` VARCHAR(50) DEFAULT NULL COMMENT '消费类别',
    `status` VARCHAR(50) NOT NULL DEFAULT 'unreimbursed' COMMENT '状态：unreimbursed/exported/reimbursed/voided/pendingReceipt/pendingConfirm/noReceipt',
    `image_paths` TEXT DEFAULT NULL COMMENT '图片路径（JSON数组，legacy 字段）',
    `images` JSON DEFAULT NULL COMMENT '图片对象数组（ReceiptImage JSON）',
    `notes` VARCHAR(500) DEFAULT NULL COMMENT '备注',
    `source_record_id` VARCHAR(36) DEFAULT NULL COMMENT '来源记录ID（补票关联）',
    `is_anomalous` INT NOT NULL DEFAULT 0 COMMENT '异常标记：0正常 1异常',
    `status_changed_at` DATETIME DEFAULT NULL COMMENT '状态变更时间',
    `exported_at` DATETIME DEFAULT NULL COMMENT '导出时间',
    `invoice_url` VARCHAR(500) DEFAULT NULL COMMENT '开票链接（扫码开票）',
    `deleted_at` DATETIME DEFAULT NULL COMMENT '软删除时间戳（墓碑，sync 用）',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_user_id` (`user_id`),
    KEY `idx_entity_id` (`entity_id`),
    KEY `idx_invoice_number` (`invoice_number`),
    KEY `idx_tickets_expense_date` (`expense_date`),
    KEY `idx_tickets_status` (`status`),
    KEY `idx_tickets_created_at` (`created_at`),
    KEY `idx_tickets_deleted_at` (`deleted_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='票据表';

-- ============================================================
-- 出差行程表（业务表，deleted_at 墓碑 + trip_type）
-- ============================================================
CREATE TABLE IF NOT EXISTS `trips` (
    `id` VARCHAR(36) NOT NULL COMMENT '主键ID（UUID）',
    `user_id` VARCHAR(36) NOT NULL COMMENT '用户ID',
    `entity_id` VARCHAR(36) DEFAULT NULL COMMENT '报销主体ID',
    `trip_type` VARCHAR(50) NOT NULL DEFAULT 'business' COMMENT '出差类型',
    `title` VARCHAR(200) NOT NULL COMMENT '行程标题',
    `destination` VARCHAR(200) DEFAULT NULL COMMENT '目的地',
    `start_date` DATETIME DEFAULT NULL COMMENT '开始日期',
    `end_date` DATETIME DEFAULT NULL COMMENT '结束日期',
    `company` VARCHAR(200) DEFAULT NULL COMMENT '出差公司',
    `has_budget` INT NOT NULL DEFAULT 0 COMMENT '是否有预算：0否 1是',
    `budget_items` TEXT DEFAULT NULL COMMENT '预算明细（JSON）',
    `notes` VARCHAR(500) DEFAULT NULL COMMENT '备注',
    `calendar_event_id` VARCHAR(100) DEFAULT NULL COMMENT '日历事件ID',
    `reminder_id` VARCHAR(100) DEFAULT NULL COMMENT '提醒ID',
    `deleted_at` DATETIME DEFAULT NULL COMMENT '软删除时间戳（墓碑，sync 用）',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_user_id` (`user_id`),
    KEY `idx_entity_id` (`entity_id`),
    KEY `idx_trips_deleted_at` (`deleted_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='出差行程表';

-- ============================================================
-- 查重黑名单表（业务表，deleted_at 墓碑 + entity_id + expires_at）
-- ============================================================
CREATE TABLE IF NOT EXISTS `duplicate_blacklist` (
    `id` VARCHAR(36) NOT NULL COMMENT '主键ID（UUID）',
    `user_id` VARCHAR(36) NOT NULL COMMENT '用户ID',
    `entity_id` VARCHAR(36) DEFAULT NULL COMMENT '报销主体ID',
    `invoice_number` VARCHAR(50) NOT NULL COMMENT '发票号码',
    `source_ticket_id` VARCHAR(36) DEFAULT NULL COMMENT '来源票据ID',
    `expires_at` DATETIME DEFAULT NULL COMMENT '过期时间（默认1年；NULL 视为永不过期）',
    `deleted_at` DATETIME DEFAULT NULL COMMENT '软删除时间戳（墓碑，sync 用）',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_user_id` (`user_id`),
    KEY `idx_blacklist_entity_id` (`entity_id`),
    KEY `idx_invoice_number` (`invoice_number`),
    KEY `idx_blacklist_deleted_at` (`deleted_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='查重黑名单表';

-- ============================================================
-- 上传文件表（非同步表，用 is_deleted；file 模块，通过 tickets.images JSON 引用无外键）
-- ============================================================
CREATE TABLE IF NOT EXISTS `uploaded_files` (
    `id` VARCHAR(36) NOT NULL COMMENT '主键ID（UUID）',
    `user_id` VARCHAR(36) NOT NULL COMMENT '上传用户ID',
    `file_name` VARCHAR(255) DEFAULT NULL COMMENT '原始文件名',
    `file_size` BIGINT UNSIGNED DEFAULT NULL COMMENT '文件大小（字节）',
    `content_type` VARCHAR(100) DEFAULT NULL COMMENT 'MIME类型',
    `storage_type` VARCHAR(20) NOT NULL DEFAULT 'local' COMMENT '存储类型：local/oss',
    `storage_path` VARCHAR(500) NOT NULL COMMENT '存储路径（local:文件系统 / oss:object key）',
    `access_url` VARCHAR(500) DEFAULT NULL COMMENT '访问URL（OSS须签名URL）',
    `sha256` VARCHAR(64) DEFAULT NULL COMMENT '文件SHA256（去重预留）',
    `is_deleted` INT NOT NULL DEFAULT 0 COMMENT '软删除标记：0正常 1已删除',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_user_id` (`user_id`),
    KEY `idx_sha256` (`sha256`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='上传文件表';
