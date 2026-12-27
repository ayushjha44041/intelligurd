import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, EmailStr, Field, StringConstraints

from app.core.permissions import ROLES

Email = Annotated[EmailStr, AfterValidator(str.lower)]
Password = Annotated[str, Field(min_length=12, max_length=128)]
Token = Annotated[str, Field(min_length=16, max_length=128)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
RoleName = Literal[ROLES]


class LoginIn(BaseModel):
    email: Email
    password: str = Field(min_length=1, max_length=128)


class RegisterIn(BaseModel):
    token: Token
    full_name: Name
    password: Password


class ForgotIn(BaseModel):
    email: Email


class ResetIn(BaseModel):
    token: Token
    password: Password


class InviteIn(BaseModel):
    email: Email
    role: RoleName


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: str
    permissions: list[str]
    is_active: bool
    created_at: datetime

    @classmethod
    def of(cls, user) -> "UserOut":
        return cls(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role.name,
            permissions=sorted(p.code for p in user.role.permissions),
            is_active=user.is_active,
            created_at=user.created_at,
        )


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class InviteOut(BaseModel):
    email: str
    role: str
    expires_at: datetime
    invite_url: str


class Message(BaseModel):
    message: str
