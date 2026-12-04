"""Health checks for the application's dependencies."""

import logging

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def is_database_reachable(session: Session) -> bool:
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError as error:
        # Log the error type only: driver messages can include connection details.
        logger.warning("Database health check failed: %s", type(error).__name__)
        return False
    return True
