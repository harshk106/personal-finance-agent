import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator

from app.schemas.text import ensure_storable

MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128


class _Credentials(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def lower_case_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("password", check_fields=False)
    @classmethod
    def storable_password(cls, value: SecretStr) -> SecretStr:
        ensure_storable(value.get_secret_value())
        return value


class RegisterRequest(_Credentials):
    password: SecretStr = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)
    full_name: str | None = Field(default=None, max_length=200)
    invite_code: SecretStr | None = Field(default=None, max_length=200)

    @field_validator("full_name")
    @classmethod
    def storable_name(cls, value: str | None) -> str | None:
        return None if value is None else ensure_storable(value)


class LoginRequest(_Credentials):
    password: SecretStr = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str | None
    role: str
