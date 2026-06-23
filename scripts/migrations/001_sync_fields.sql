-- ============================================================
-- 阶段 0a 字段迁移：业务表加 deleted_at / trip_type / entity_id / images；tickets.status 改字符串存储
-- 适用对象：由「旧版 init_db.sql」建成的已有数据库（业务表用 is_deleted、tickets.status 为 INT）
-- 新装环境请直接用最新 init_db.sql，无需本脚本。
--
-- ⚠️ 顺序铁律：每张表必须「先回填 deleted_at（把 is_deleted=1 的软删数据搬过去），再 DROP is_deleted」，
--    否则软删墓碑永久丢失，破坏 sync 删除语义。
-- ⚠️ duplicate_blacklist.expires_at 应已存在于旧库；若目标库由极旧版建成缺该列，
--    需先单独执行：ALTER TABLE duplicate_blacklist ADD COLUMN expires_at DATETIME NULL COMMENT '过期时间（默认1年）';
-- ============================================================

-- 1. tickets 表
ALTER TABLE tickets ADD COLUMN deleted_at DATETIME NULL DEFAULT NULL COMMENT '软删除时间戳';
ALTER TABLE tickets ADD COLUMN images JSON NULL DEFAULT NULL COMMENT '图片对象数组（ReceiptImage JSON）';
CREATE INDEX idx_tickets_deleted_at ON tickets(deleted_at);

-- 1a. tickets.status: INT → VARCHAR(50)（枚举统一存字符串，对齐 iOS rawValue；见 0b）
ALTER TABLE tickets ADD COLUMN status_new VARCHAR(50) NULL COMMENT '新状态（字符串）';
UPDATE tickets SET status_new = CASE status
    WHEN 0 THEN 'unreimbursed'
    WHEN 1 THEN 'exported'
    WHEN 2 THEN 'reimbursed'
    WHEN 3 THEN 'voided'
    WHEN 4 THEN 'pendingReceipt'
    WHEN 5 THEN 'pendingConfirm'
    WHEN 6 THEN 'noReceipt'
    ELSE 'unreimbursed'
END;
-- NULL 兜底：SQL 三值逻辑下 CASE NULL 不走 ELSE 分支，status 若意外为 NULL 则 status_new 仍为 NULL
UPDATE tickets SET status_new = 'unreimbursed' WHERE status_new IS NULL;
ALTER TABLE tickets DROP COLUMN status;
ALTER TABLE tickets CHANGE COLUMN status_new status VARCHAR(50) NOT NULL DEFAULT 'unreimbursed'
    COMMENT '状态：unreimbursed/exported/reimbursed/voided/pendingReceipt/pendingConfirm/noReceipt';

-- 1b. 回填软删墓碑，再删 is_deleted
UPDATE tickets SET deleted_at = NOW() WHERE is_deleted = 1 AND deleted_at IS NULL;
ALTER TABLE tickets DROP COLUMN is_deleted;

-- 2. trips 表
ALTER TABLE trips ADD COLUMN deleted_at DATETIME NULL DEFAULT NULL COMMENT '软删除时间戳';
ALTER TABLE trips ADD COLUMN trip_type VARCHAR(50) NOT NULL DEFAULT 'business' COMMENT '出差类型' AFTER entity_id;
CREATE INDEX idx_trips_deleted_at ON trips(deleted_at);
UPDATE trips SET deleted_at = NOW() WHERE is_deleted = 1 AND deleted_at IS NULL;
ALTER TABLE trips DROP COLUMN is_deleted;

-- 3. reimbursement_entities 表
ALTER TABLE reimbursement_entities ADD COLUMN deleted_at DATETIME NULL DEFAULT NULL COMMENT '软删除时间戳';
CREATE INDEX idx_entities_deleted_at ON reimbursement_entities(deleted_at);
UPDATE reimbursement_entities SET deleted_at = NOW() WHERE is_deleted = 1 AND deleted_at IS NULL;
ALTER TABLE reimbursement_entities DROP COLUMN is_deleted;

-- 4. duplicate_blacklist 表（expires_at 已存在，不重复加）
ALTER TABLE duplicate_blacklist ADD COLUMN deleted_at DATETIME NULL DEFAULT NULL COMMENT '软删除时间戳';
ALTER TABLE duplicate_blacklist ADD COLUMN entity_id VARCHAR(36) NULL DEFAULT NULL COMMENT '报销主体ID' AFTER user_id;
CREATE INDEX idx_blacklist_deleted_at ON duplicate_blacklist(deleted_at);
CREATE INDEX idx_blacklist_entity_id ON duplicate_blacklist(entity_id);
UPDATE duplicate_blacklist SET deleted_at = NOW() WHERE is_deleted = 1 AND deleted_at IS NULL;
ALTER TABLE duplicate_blacklist DROP COLUMN is_deleted;
