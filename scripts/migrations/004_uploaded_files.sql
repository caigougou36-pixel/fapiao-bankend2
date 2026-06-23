-- ============================================================
-- 阶段 1：上传文件表（file 模块用）
-- 通过 tickets.images JSON 引用，无外键约束；删除 Ticket 不级联删文件（GC 清孤儿）
-- 非同步表，用 is_deleted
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
