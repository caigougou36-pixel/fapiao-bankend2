-- ============================================================
-- 登登小票后端 - 数据库初始化脚本
-- 数据库：MySQL 9.0
-- 字符集：utf8mb4
-- ============================================================

-- 创建数据库（如果不存在）
CREATE DATABASE IF NOT EXISTS `dengdengxiaopiao`
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;

USE `dengdengxiaopiao`;

-- ============================================================
-- 短信验证码表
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
-- 用户表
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
-- 用户配置表
-- ============================================================
CREATE TABLE IF NOT EXISTS `user_settings` (
    `id` VARCHAR(36) NOT NULL COMMENT '主键ID（UUID）',
    `user_id` VARCHAR(36) NOT NULL COMMENT '用户ID',
    `setting_key` VARCHAR(100) NOT NULL COMMENT '配置键名',
    `setting_value` TEXT DEFAULT NULL COMMENT '配置值（JSON格式）',
    `is_deleted` INT NOT NULL DEFAULT 0 COMMENT '软删除标记：0正常 1已删除',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_user_setting` (`user_id`, `setting_key`),
    KEY `idx_user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户配置表';

-- ============================================================
-- 报销主体表（预留）
-- ============================================================
CREATE TABLE IF NOT EXISTS `reimbursement_entities` (
    `id` VARCHAR(36) NOT NULL COMMENT '主键ID（UUID）',
    `user_id` VARCHAR(36) NOT NULL COMMENT '用户ID',
    `name` VARCHAR(100) NOT NULL COMMENT '主体名称',
    `entity_type` VARCHAR(50) DEFAULT NULL COMMENT '主体类型',
    `theme_color` VARCHAR(20) DEFAULT NULL COMMENT '主题色',
    `is_default` INT NOT NULL DEFAULT 0 COMMENT '是否默认：0否 1是',
    `is_deleted` INT NOT NULL DEFAULT 0 COMMENT '软删除标记：0正常 1已删除',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='报销主体表';

-- ============================================================
-- 票据表（预留）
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
    `status` INT NOT NULL DEFAULT 0 COMMENT '状态：0未报销 1已导出 2已报销 3已作废 4待补票 5待确认 6无票',
    `image_paths` TEXT DEFAULT NULL COMMENT '图片路径（JSON数组）',
    `notes` VARCHAR(500) DEFAULT NULL COMMENT '备注',
    `source_record_id` VARCHAR(36) DEFAULT NULL COMMENT '来源记录ID（补票关联）',
    `is_anomalous` INT NOT NULL DEFAULT 0 COMMENT '异常标记：0正常 1异常',
    `status_changed_at` DATETIME DEFAULT NULL COMMENT '状态变更时间',
    `exported_at` DATETIME DEFAULT NULL COMMENT '导出时间',
    `is_deleted` INT NOT NULL DEFAULT 0 COMMENT '软删除标记：0正常 1已删除',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_user_id` (`user_id`),
    KEY `idx_entity_id` (`entity_id`),
    KEY `idx_invoice_number` (`invoice_number`),
    KEY `idx_expense_date` (`expense_date`),
    KEY `idx_status` (`status`),
    KEY `idx_created_at` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='票据表';

-- ============================================================
-- 出差行程表（预留）
-- ============================================================
CREATE TABLE IF NOT EXISTS `trips` (
    `id` VARCHAR(36) NOT NULL COMMENT '主键ID（UUID）',
    `user_id` VARCHAR(36) NOT NULL COMMENT '用户ID',
    `entity_id` VARCHAR(36) DEFAULT NULL COMMENT '报销主体ID',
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
    `is_deleted` INT NOT NULL DEFAULT 0 COMMENT '软删除标记：0正常 1已删除',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_user_id` (`user_id`),
    KEY `idx_entity_id` (`entity_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='出差行程表';

-- ============================================================
-- 查重黑名单表（预留）
-- ============================================================
CREATE TABLE IF NOT EXISTS `duplicate_blacklist` (
    `id` VARCHAR(36) NOT NULL COMMENT '主键ID（UUID）',
    `user_id` VARCHAR(36) NOT NULL COMMENT '用户ID',
    `invoice_number` VARCHAR(50) NOT NULL COMMENT '发票号码',
    `source_ticket_id` VARCHAR(36) DEFAULT NULL COMMENT '来源票据ID',
    `expires_at` DATETIME DEFAULT NULL COMMENT '过期时间（默认1年）',
    `is_deleted` INT NOT NULL DEFAULT 0 COMMENT '软删除标记：0正常 1已删除',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_user_id` (`user_id`),
    KEY `idx_invoice_number` (`invoice_number`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='查重黑名单表';
