"""
认证服务
处理用户登录、令牌生成、令牌刷新等核心认证逻辑
验证码基于 DB 存储，登录时真正校验
"""
import logging
import random
from datetime import datetime, timedelta, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.models.user import User
from app.models.sms_code import SmsCode
from app.utils.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.config.settings import settings

logger = logging.getLogger(__name__)


class AuthService:
    """认证服务类"""

    @staticmethod
    async def send_sms_code(db: AsyncSession, phone: str) -> str:
        """
        发送短信验证码
        - 60s 频率限制
        - 存入 DB（5 分钟有效）
        - 开发模式 logger 输出，生产对接短信服务商
        """
        # 频率限制：60s 内不可重复发送
        recent_result = await db.execute(
            select(SmsCode)
            .where(SmsCode.phone == phone)
            .where(SmsCode.created_at > datetime.now() - timedelta(seconds=60))
            .order_by(SmsCode.created_at.desc())
        )
        if recent_result.scalar_one_or_none():
            raise ValueError("发送过于频繁，请稍后再试")

        code = str(random.randint(100000, 999999))
        entry = SmsCode(
            phone=phone,
            code=code,
            expires_at=datetime.now() + timedelta(minutes=settings.SMS_CODE_EXPIRE_MINUTES),
        )
        db.add(entry)
        await db.flush()
        await db.commit()

        if settings.DEBUG:
            logger.info(f"[开发模式] 验证码: {phone} -> {code}")
            return code
        # TODO: 对接短信服务商
        logger.info(f"验证码已发送: {phone}")
        return code

    @staticmethod
    async def sms_login(db: AsyncSession, phone: str, code: str) -> dict:
        """
        短信验证码登录
        1. 校验验证码格式
        2. 比对 DB 中最新未使用、未过期的验证码
        3. 查找或创建用户（处理竞态）
        4. 生成 JWT 令牌对
        """
        # 校验验证码格式
        if not code.isdigit() or len(code) not in (4, 6):
            raise ValueError("验证码格式错误")

        # 查最新一条未使用、未过期的验证码
        result = await db.execute(
            select(SmsCode)
            .where(SmsCode.phone == phone)
            .where(SmsCode.used == False)  # noqa: E712
            .where(SmsCode.expires_at > datetime.now())
            .order_by(SmsCode.created_at.desc())
            .limit(1)
        )
        stored = result.scalar_one_or_none()
        if not stored or stored.code != code:
            raise ValueError("验证码错误或已过期")

        # find-or-create（处理竞态：捕获 IntegrityError）
        result = await db.execute(select(User).where(User.phone == phone))
        user = result.scalar_one_or_none()
        if not user:
            try:
                user = User(
                    phone=phone,
                    nickname=f"用户{phone[-4:]}",
                )
                db.add(user)
                await db.flush()
                logger.info(f"新用户注册: {phone}")
            except IntegrityError:
                await db.rollback()
                result = await db.execute(select(User).where(User.phone == phone))
                user = result.scalar_one()

        # 检查用户状态
        if user.status != 1:
            raise ValueError("账号已被禁用")

        # 标记验证码已使用
        stored.used = True
        # 更新登录信息
        user.last_login_at = datetime.now(timezone.utc)
        await db.flush()
        await db.commit()

        # 生成令牌
        user_id = str(user.id)
        access_token = create_access_token(user_id)
        refresh_token = create_refresh_token(user_id)

        logger.info(f"用户登录成功: {phone}")

        return {
            "user_id": user_id,
            "phone": user.phone,
            "nickname": user.nickname,
            "avatar": user.avatar,
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "refresh_expires_in": settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        }

    @staticmethod
    async def wechat_login(db: AsyncSession, code: str, user_info: dict = None) -> dict:
        """微信登录（预留接口）"""
        raise NotImplementedError("微信登录功能待实现")

    @staticmethod
    async def password_register(db: AsyncSession, username: str, password: str) -> dict:
        """用户名密码注册。密码 bcrypt 加密存储。"""
        existing = (
            await db.execute(select(User).where(User.username == username))
        ).scalar_one_or_none()
        if existing:
            raise ValueError("用户名已存在")
        user = User(
            username=username,
            password_hash=hash_password(password),
            nickname=username,
            status=1,
        )
        db.add(user)
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            raise ValueError("用户名已存在")
        logger.info(f"新用户注册(用户名密码): {username}")
        return {
            "user_id": str(user.id),
            "username": user.username,
            "nickname": user.nickname,
        }

    @staticmethod
    async def password_login(db: AsyncSession, username: str, password: str) -> dict:
        """用户名密码登录：校验 → 生成令牌 → 返回用户信息。"""
        user = (
            await db.execute(select(User).where(User.username == username))
        ).scalar_one_or_none()
        # 用户不存在 / 未设密码 / 密码不符，统一报「用户名或密码错误」（不暴露用户是否存在）
        if not user or not user.password_hash or not verify_password(password, user.password_hash):
            raise ValueError("用户名或密码错误")
        if user.status != 1:
            raise ValueError("账号已被禁用")
        user.last_login_at = datetime.now(timezone.utc)
        await db.commit()

        user_id = str(user.id)
        access_token = create_access_token(user_id)
        refresh_token = create_refresh_token(user_id)
        logger.info(f"用户登录成功(用户名密码): {username}")
        return {
            "user_id": user_id,
            "username": user.username,
            "nickname": user.nickname,
            "avatar": user.avatar,
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "refresh_expires_in": settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        }

    @staticmethod
    async def get_user_info(db: AsyncSession, user_id: str) -> dict:
        """根据 user_id 获取当前用户信息（/me 用）。"""
        user = (
            await db.execute(select(User).where(User.id == user_id))
        ).scalar_one_or_none()
        if not user or user.is_deleted == 1:
            raise ValueError("用户不存在")
        return {
            "user_id": str(user.id),
            "username": user.username,
            "phone": user.phone,
            "nickname": user.nickname,
            "avatar": user.avatar,
            "status": user.status,
            "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
        }

    @staticmethod
    async def refresh_token(db: AsyncSession, refresh_token_str: str) -> dict:
        """
        刷新令牌
        1. 解析刷新令牌
        2. 校验令牌类型
        3. 查 DB 复查用户状态（Issue 4）
        4. 生成新的令牌对
        """
        try:
            payload = decode_token(refresh_token_str)

            if payload.get("type") != "refresh":
                raise ValueError("无效的令牌类型")

            user_id = payload.get("sub")
            if not user_id:
                raise ValueError("令牌缺少用户信息")

            # 查 DB 复查用户存在性 + 状态
            result = await db.execute(select(User).where(User.id == user_id))
            user = result.scalar_one_or_none()
            if not user or user.is_deleted == 1:
                raise ValueError("用户不存在或已删除")
            if user.status != 1:
                raise ValueError("账号已被禁用")

            new_access = create_access_token(user_id)
            new_refresh = create_refresh_token(user_id)

            return {
                "access_token": new_access,
                "refresh_token": new_refresh,
                "token_type": "bearer",
                "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
                "refresh_expires_in": settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
            }

        except ValueError:
            raise
        except Exception as e:
            logger.error(f"令牌刷新失败: {e}")
            raise ValueError("刷新令牌无效或已过期")
