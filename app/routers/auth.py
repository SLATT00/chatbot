import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import User
from app.schemas import AuthRequest, TokenOut, UserOut
from app.security import create_token, hash_password, verify_password

logger = logging.getLogger("app")
router = APIRouter(prefix="/auth", tags=["Аутентификация"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(data: AuthRequest, db: AsyncSession = Depends(get_db)) -> User:
    exists = await db.scalar(select(User).where(User.username == data.username))
    if exists:
        raise HTTPException(status.HTTP_409_CONFLICT, "Пользователь с таким именем уже существует")

    user = User(username=data.username, password_hash=hash_password(data.password))
    db.add(user)
    await db.commit()
    logger.info("Зарегистрирован пользователь %s", user.username)
    return user


@router.post("/login", response_model=TokenOut)
async def login(data: AuthRequest, db: AsyncSession = Depends(get_db)) -> TokenOut:
    user = await db.scalar(select(User).where(User.username == data.username))
    if user is None or not verify_password(data.password, user.password_hash):
        logger.warning("Неудачная попытка входа: %s", data.username)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверное имя пользователя или пароль")
    logger.info("Пользователь %s вошёл", user.username)
    return TokenOut(access_token=create_token(user.id))
