from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import OperationalError

from app.api.errors import database_unavailable_handler, validation_error_handler
from app.api.routes import auth, health
from app.core.config import get_settings
from app.core.csrf import OriginCheckMiddleware

settings = get_settings()

app = FastAPI(
    title="Personal Finance AI",
    description="Personal financial intelligence platform",
    version=settings.app_version,
)

# Added first, so CORS wraps it and rejected requests still get CORS headers.
app.add_middleware(OriginCheckMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(OperationalError, database_unavailable_handler)

app.include_router(health.router)
app.include_router(auth.router)
