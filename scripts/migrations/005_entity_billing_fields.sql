-- 005_entity_billing_fields.sql
-- 扫码开票：报销主体 +7 开票字段（v2 拆分，全 nullable）
ALTER TABLE reimbursement_entities ADD COLUMN invoice_title VARCHAR(100) NULL COMMENT '开票名称';
ALTER TABLE reimbursement_entities ADD COLUMN tax_id VARCHAR(50) NULL COMMENT '统一社会信用代码/税号';
ALTER TABLE reimbursement_entities ADD COLUMN register_address VARCHAR(255) NULL COMMENT '注册地址';
ALTER TABLE reimbursement_entities ADD COLUMN register_phone VARCHAR(50) NULL COMMENT '注册电话';
ALTER TABLE reimbursement_entities ADD COLUMN bank_name VARCHAR(100) NULL COMMENT '开户银行';
ALTER TABLE reimbursement_entities ADD COLUMN bank_account_number VARCHAR(50) NULL COMMENT '银行账号';
ALTER TABLE reimbursement_entities ADD COLUMN invoice_email VARCHAR(100) NULL COMMENT '接收发票邮箱';
