import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Message, Session, User
from app.schemas import MessageCreate, MessageOut, ReplyOut, SessionOut
from app.security import get_current_user
from app.services.bot import get_bot_reply

logger = logging.getLogger("app")
router = APIRouter(prefix="/chat", tags=["Чат"])


async def get_own_session(session_id: int, user: User, db: AsyncSession) -> Session:
    """Находит сессию и проверяет, что она принадлежит текущему пользователю."""
    session = await db.get(Session, session_id)
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Сессия не найдена")
    if session.user_id != user.id:
        logger.warning("%s пытался открыть чужую сессию %s", user.username, session_id)
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Нет доступа к этой сессии")
    return session


@router.post("/session", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
async def create_session(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> Session:
    session = Session(user_id=user.id)
    db.add(session)
    await db.commit()
    logger.info("Создана сессия %s для %s", session.id, user.username)
    return session


@router.post("/message", response_model=ReplyOut)
async def send_message(
    data: MessageCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReplyOut:
    session = await get_own_session(data.session_id, user, db)

    user_msg = Message(session_id=session.id, sender="user", text=data.text)
    bot_msg = Message(session_id=session.id, sender="bot", text=get_bot_reply(data.text))
    db.add_all([user_msg, bot_msg])  # оба сообщения сохраняются в историю
    await db.commit()

    return ReplyOut(
        user_message=MessageOut.model_validate(user_msg),
        bot_message=MessageOut.model_validate(bot_msg),
    )


@router.get("/history/{session_id}", response_model=list[MessageOut])
async def get_history(
    session_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[Message]:
    await get_own_session(session_id, user, db)
    result = await db.scalars(
        select(Message).where(Message.session_id == session_id).order_by(Message.id)
    )
    return list(result)
