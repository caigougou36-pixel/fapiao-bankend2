"""
全局配置模块
所有环境变量、数据库、Redis、OSS 等配置集中管理
禁止硬编码，全部通过环境变量读取
"""
from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    """全局配置类，从 .env 文件或环境变量读取"""

    # ==================== 应用基础配置 ====================
    APP_NAME: str = "登登小票后端"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False  # 默认 False，裸跑不带 .env 时不进调试模式
    API_PREFIX: str = "/api/v1"
    SERVER_HOST: str = "0.0.0.0"
    SERVER_PORT: int = 8000

    # ==================== 数据库配置（MySQL） ====================
    DB_HOST: str = "127.0.0.1"
    DB_PORT: int = 3306
    DB_USER: str = "root"
    DB_PASSWORD: str = ""  # 必须通过 .env 设置
    DB_NAME: str = "dengdengxiaopiao"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_RECYCLE: int = 3600

    @property
    def DATABASE_URL(self) -> str:
        """异步数据库连接地址"""
        return (
            f"mysql+aiomysql://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
            f"?charset=utf8mb4"
        )

    @property
    def DATABASE_URL_SYNC(self) -> str:
        """同步数据库连接地址（SQLAdmin 使用）"""
        return (
            f"mysql+pymysql://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
            f"?charset=utf8mb4"
        )

    # ==================== Redis 配置 ====================
    REDIS_HOST: str = "127.0.0.1"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str = ""
    REDIS_DB: int = 0

    @property
    def REDIS_URL(self) -> str:
        """Redis 连接地址"""
        if self.REDIS_PASSWORD:
            return (
                f"redis://:{self.REDIS_PASSWORD}"
                f"@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
            )
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    # ==================== JWT 配置 ====================
    JWT_SECRET_KEY: str = ""  # 必须通过 .env 设置，启动时校验
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120          # 访问令牌有效期（分钟）
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30             # 刷新令牌有效期（天）

    # ==================== 文件存储配置 ====================
    # 存储模式：local（本地）或 oss（阿里云）
    STORAGE_MODE: str = "local"
    LOCAL_STORAGE_PATH: str = "./uploads"

    # 阿里云 OSS 配置
    OSS_ACCESS_KEY_ID: str = ""
    OSS_ACCESS_KEY_SECRET: str = ""
    OSS_ENDPOINT: str = "oss-cn-hangzhou.aliyuncs.com"
    OSS_BUCKET_NAME: str = ""
    OSS_CUSTOM_DOMAIN: str = ""
    OSS_UPLOAD_MAX_SIZE: int = 10 * 1024 * 1024     # 最大 10MB

    # ==================== CORS 跨域配置 ====================
    # 本服务用 Bearer Header（非 cookie），allow_credentials=False 时可通配 *
    # 生产环境请在 .env 中覆盖为明确域名列表
    CORS_ORIGINS: List[str] = ["*"]
    CORS_ALLOW_METHODS: List[str] = ["GET", "POST", "PUT", "DELETE", "OPTIONS"]
    CORS_ALLOW_HEADERS: List[str] = ["Authorization", "Content-Type"]
    CORS_ALLOW_CREDENTIALS: bool = False

    # ==================== 短信配置（预留） ====================
    SMS_PROVIDER: str = "aliyun"                     # 短信服务商
    SMS_ACCESS_KEY: str = ""
    SMS_ACCESS_SECRET: str = ""
    SMS_SIGN_NAME: str = ""
    SMS_TEMPLATE_CODE: str = ""
    SMS_CODE_EXPIRE_MINUTES: int = 5                 # 验证码有效期（分钟）
    SMS_DAILY_LIMIT: int = 10                        # 每日发送上限

    # ==================== 日志配置 ====================
    LOG_LEVEL: str = "INFO"
    LOG_DIR: str = "./logs"
    LOG_MAX_SIZE: int = 10                           # 单个日志文件最大 MB
    LOG_BACKUP_COUNT: int = 7                        # 保留日志文件数量

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


# 全局配置单例
settings = Settings()


def validate_settings() -> None:
    """
    启动时校验关键配置，阻止不安全启动
    - 非 DEBUG 模式下 JWT_SECRET_KEY 必须 ≥32
    - DB_PASSWORD 不能为空
    """
    if not settings.JWT_SECRET_KEY:
        raise RuntimeError("JWT_SECRET_KEY 未配置，请在 .env 中设置")
    if not settings.DEBUG and len(settings.JWT_SECRET_KEY) < 32:
        raise RuntimeError("生产环境 JWT_SECRET_KEY 长度需 ≥32")
    if not settings.DB_PASSWORD:
        raise RuntimeError("DB_PASSWORD 未配置，请在 .env 中设置")
