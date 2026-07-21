from fastapi import APIRouter, Depends
from pydantic import BaseModel

from auth import CurrentUser, get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


class CurrentUserOut(BaseModel):
    id: str
    email: str
    display_name: str | None
    avatar_url: str | None


@router.get("/me", response_model=CurrentUserOut)
def me(current: CurrentUser = Depends(get_current_user)):
    return CurrentUserOut(
        id=str(current.id),
        email=current.email,
        display_name=current.display_name,
        avatar_url=current.avatar_url,
    )
