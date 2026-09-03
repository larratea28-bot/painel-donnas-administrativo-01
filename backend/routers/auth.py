"""Auth endpoints: login + me."""
from fastapi import APIRouter, HTTPException, Depends

from core import db, verify_password, create_token, get_current_user
from models import LoginRequest, LoginResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
async def login(body: LoginRequest):
    user = await db.users.find_one({"username": body.username})
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Usuário ou senha inválidos")
    token = create_token(user["username"])
    return LoginResponse(token=token, username=user["username"], module=user.get("module", "vault"))


@router.get("/me")
async def me(current_user: str = Depends(get_current_user)):
    user = await db.users.find_one({"username": current_user})
    return {"username": current_user, "module": (user or {}).get("module", "vault")}
