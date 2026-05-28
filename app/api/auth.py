from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.jwt import create_access_token
from app.config import Settings, get_settings
from app.schemas.auth import LoginRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(
    body: LoginRequest,
    settings: Annotated[Settings, Depends(get_settings)],
) -> TokenResponse:
    if body.username != settings.auth_username or body.password != settings.auth_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )
    token = create_access_token(settings, subject=body.username)
    return TokenResponse(access_token=token)
