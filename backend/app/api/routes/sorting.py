"""Sort uncategorised transactions a payee at a time. All routes require sign-in."""

from typing import Annotated

import anthropic
from fastapi import APIRouter, Depends, HTTPException, status

from app.agents import categoriser
from app.agents.client import SETUP_HELP, get_client, is_missing_credentials
from app.api.dependencies import CurrentUser, DbSession
from app.api.routes.finance import _period
from app.core.config import get_settings
from app.schemas.finance import (
    SortApplied,
    SortApply,
    SortGroup,
    SortGroups,
    SortSuggestion,
)
from app.services import categories, sorting

router = APIRouter(prefix="/sort", tags=["sorting"])

Client = Annotated[anthropic.Anthropic, Depends(get_client)]
Period = Annotated[tuple[str | None, int | None], Depends(_period)]
SHOWN = 30


@router.get("/groups", response_model=SortGroups)
def get_groups(period: Period, me: CurrentUser, db: DbSession):
    found = sorting.groups(db, me.user.id, *period)
    return SortGroups(
        total_groups=len(found),
        total_transactions=sum(group.count for group in found),
        groups=[
            SortGroup(
                key=group.key,
                direction=group.direction,
                count=group.count,
                total=group.total,
                transaction_ids=group.transaction_ids,
                samples=group.samples,
            )
            for group in found[:SHOWN]
        ],
    )


@router.post("/apply", response_model=SortApplied)
def apply_group(body: SortApply, me: CurrentUser, db: DbSession):
    return SortApplied(sorted=sorting.apply(db, me.user.id, body.transaction_ids, body.category_id))


# Plain `def`: the model call blocks, so it runs in the thread pool.
@router.post("/suggest", response_model=list[SortSuggestion])
def suggest(period: Period, me: CurrentUser, db: DbSession, client: Client):
    settings = get_settings()
    found = sorting.groups(db, me.user.id, *period)[: categoriser.MAX_GROUPS]
    choices = [
        c for c in categories.list_categories(db, me.user.id) if c.category_type != "TRANSFER"
    ]
    try:
        chosen = categoriser.suggest(
            found,
            choices,
            client=client,
            model=settings.assistant_model,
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
                status.HTTP_502_BAD_GATEWAY, "The assistant could not suggest. Try again."
            ) from None
        raise
    names = {c.id: c.name for c in choices}
    return [
        SortSuggestion(key=key, category_id=category_id, category=names[category_id])
        for key, category_id in chosen.items()
    ]
