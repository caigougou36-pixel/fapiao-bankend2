-- 扫码开票：tickets +invoice_url 列（商家开票链接，pendingReceipt 占位阶段记录）
ALTER TABLE tickets ADD COLUMN invoice_url VARCHAR(500) NULL COMMENT '开票链接（扫码开票）';
