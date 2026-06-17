"""
认证路由
登录、注册、令牌刷新等接口
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.session import get_db
from app.schemas.auth import (
    SMSCodeRequest,
    SMSLoginRequest,
    WechatLoginRequest,
    TokenRefreshRequest,
    PasswordRegisterRequest,
    PasswordLoginRequest,
)
from app.schemas.response import ResponseBase
from app.services.auth import AuthService
from app.utils.security import get_current_user
from app.utils.response import success, error

router = APIRouter(prefix="/api/v1/auth", tags=["认证管理"])


@router.post(
    "/sms/send",
    summary="发送短信验证码",
    description="向指定手机号发送 6 位数字验证码，60s 频率限制，5 分钟有效",
    response_model=ResponseBase,
)
async def send_sms_code(req: SMSCodeRequest, db: AsyncSession = Depends(get_db)):
    """发送短信验证码（存入 DB，登录时比对）"""
    try:
        await AuthService.send_sms_code(db, req.phone)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    # 出于安全考虑，不再在响应 JSON 中回显验证码明文（即使 DEBUG 模式）
    # 开发环境请查看服务端日志
    return success(msg="验证码发送成功")


@router.post(
    "/login/sms",
    summary="短信验证码登录",
    description="使用手机号 + 验证码登录，首次登录自动注册",
    response_model=ResponseBase,
)
async def sms_login(req: SMSLoginRequest, db: AsyncSession = Depends(get_db)):
    """短信验证码登录"""
    try:
        result = await AuthService.sms_login(db, req.phone, req.code)
        return success(data=result, msg="登录成功")
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post(
    "/register",
    summary="用户名密码注册",
    description="用户名 + 密码注册（密码 bcrypt 加密存储）",
    response_model=ResponseBase,
)
async def password_register(req: PasswordRegisterRequest, db: AsyncSession = Depends(get_db)):
    """用户名密码注册"""
    try:
        result = await AuthService.password_register(db, req.username, req.password)
        return success(data=result, msg="注册成功")
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post(
    "/login",
    summary="用户名密码登录",
    description="用户名 + 密码登录，返回访问令牌与用户信息",
    response_model=ResponseBase,
)
async def password_login(req: PasswordLoginRequest, db: AsyncSession = Depends(get_db)):
    """用户名密码登录"""
    try:
        result = await AuthService.password_login(db, req.username, req.password)
        return success(data=result, msg="登录成功")
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))


@router.post(
    "/login/wechat",
    summary="微信登录",
    description="使用微信授权 code 登录",
    response_model=ResponseBase,
)
async def wechat_login(
    req: WechatLoginRequest, db: AsyncSession = Depends(get_db)
):
    """微信登录"""
    try:
        result = await AuthService.wechat_login(db, req.code, req.user_info)
        return success(data=result, msg="登录成功")
    except NotImplementedError:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="微信登录功能暂未开放",
        )


@router.post(
    "/refresh",
    summary="刷新访问令牌",
    description="使用刷新令牌获取新的访问令牌和刷新令牌",
    response_model=ResponseBase,
)
async def refresh_token(req: TokenRefreshRequest, db: AsyncSession = Depends(get_db)):
    """刷新令牌"""
    try:
        result = await AuthService.refresh_token(db, req.refresh_token)
        return success(data=result, msg="令牌刷新成功")
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e)
        )


@router.post(
    "/logout",
    summary="退出登录",
    description="退出登录（客户端清除本地令牌即可）",
    response_model=ResponseBase,
)
async def logout(current_user: dict = Depends(get_current_user)):
    """退出登录"""
    return success(msg="退出登录成功")


@router.get(
    "/me",
    summary="获取当前登录用户信息",
    description="用 access token 获取当前用户信息",
    response_model=ResponseBase,
)
async def get_me(current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """获取当前登录用户信息"""
    try:
        info = await AuthService.get_user_info(db, current_user["user_id"])
        return success(data=info)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))
