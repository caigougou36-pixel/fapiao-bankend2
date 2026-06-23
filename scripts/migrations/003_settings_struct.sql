-- ============================================================
-- 阶段 1：user_settings 从 key-value 改为单行结构化（对齐 iOS SwiftData UserSettings）
-- ⚠️ 若库内已有 key-value 数据会丢失（user_settings 未被业务使用，安全）；生产迁移前务必备份
-- ============================================================

-- 去掉旧的 key-value 结构
ALTER TABLE user_settings DROP INDEX uk_user_setting;
ALTER TABLE user_settings DROP COLUMN setting_key;
ALTER TABLE user_settings DROP COLUMN setting_value;

-- 加单行结构化字段
ALTER TABLE user_settings ADD COLUMN reminder_global_enabled TINYINT(1) NOT NULL DEFAULT 1
    COMMENT '提醒总开关：0关 1开（仅控制显示，检测始终运行）';
ALTER TABLE user_settings ADD COLUMN reminder_type_toggles TEXT NULL COMMENT '各提醒类型开关 JSON';
ALTER TABLE user_settings ADD COLUMN reminder_rules TEXT NULL COMMENT '提醒阈值规则 JSON';
ALTER TABLE user_settings ADD COLUMN export_preferences TEXT NULL COMMENT '导出偏好 JSON';

-- 每用户单行
CREATE UNIQUE INDEX uk_user_id ON user_settings(user_id);
