"""Ask the assistant about your own money. All routes require sign-in."""

from datetime import date
from typing import Annotated

import anthropic
from fastapi import APIRouter, Depends, HTTPException, status

from app.agents.assistant import answer_question
from app.agents.client import SETUP_HELP, get_client, is_missing_credentials
from app.api.dependencies import CurrentUser, DbSession
from app.core.config import get_settings
from app.schemas.finance import ChatMessageResponse, ChatRequest
from app.services import chat

router = APIRouter(prefix="/chat", tags=["assistant"])

Client = Annotated[anthropic.Anthropic, Depends(get_client)]


@router.get("", response_model=list[ChatMessageResponse])
def get_conversation(me: CurrentUser, db: DbSession):
    return chat.list_messages(db, me.user.id)


# Plain `def`: the model call blocks, so it runs in the thread pool.
@router.post("", response_model=list[ChatMessageResponse])
def ask(body: ChatRequest, me: CurrentUser, db: DbSession, client: Client):
    settings = get_settings()
    if chat.questions_in_last_hour(db, me.user.id) >= settings.assistant_questions_per_hour:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "That is a lot of questions. Try again in a while."
        )
    history = chat.history_for_model(db, me.user.id)
    try:
        answer = answer_question(
            db,
            me.user.id,
            history,
            body.message,
            client=client,
            model=settings.assistant_model,
            today=date.today(),
            fallbacks=settings.assistant_fallbacks,
        )
    except Exception as error:
        if is_missing_credentials(error):
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, SETUP_HELP) from None
        if isinstance(error, anthropic.RateLimitError | anthropic.APIConnectionError):
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE, "The assistant is busy. Try again shortly."
            ) from None
        if isinstance(error, anthropic.APIStatusError):
            raise HTTPException(
                status.HTTP_502_BAD_GATEWAY, "The assistant could not answer. Try again."
            ) from None
        raise
    return chat.save_exchange(
        db, me.user.id, body.message, answer.text, answer.sources, answer.unverified
    )


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def clear_conversation(me: CurrentUser, db: DbSession) -> None:
    chat.clear(db, me.user.id)
