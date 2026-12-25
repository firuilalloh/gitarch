"""Authentication schemas (compatible with existing Frontend + full v1 Auth & Reset Password)."""

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = " ".join(v.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Nama lengkap minimal 2 karakter.")
        return cleaned


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class GoogleUrlRequest(BaseModel):
    redirect_to: str | None = None


class GoogleCallbackRequest(BaseModel):
    code: str = Field(min_length=4, max_length=512)
    code_verifier: str | None = Field(default=None, max_length=256)


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(min_length=8, max_length=2048)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr
    redirect_to: str | None = None


class ResetPasswordRequest(BaseModel):
    access_token: str | None = Field(default=None, max_length=4096)
    code: str | None = Field(default=None, max_length=512)
    code_verifier: str | None = Field(default=None, max_length=256)
    new_password: str = Field(min_length=6, max_length=128)
