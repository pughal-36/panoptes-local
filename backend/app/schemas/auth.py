from typing import Literal
from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    display_name: str = Field(default="", max_length=120)
    state: str = Field(default="Delhi", max_length=100)
    district: str = Field(default="New Delhi", max_length=100)
    # Any client-supplied role is intentionally ignored server-side


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=120)
    password: str = Field(..., min_length=1, max_length=128)


class AuthUserOut(BaseModel):
    id: int
    username: str
    display_name: str
    role: Literal["CITIZEN", "INSPECTOR"]
    state: str
    district: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: AuthUserOut
