from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.constants import (
    DEMO_BUYER_EMAIL,
    DEMO_FARMER_EMAIL,
    ROLE_BUYER,
    ROLE_FARMER,
)
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.models.entities import BuyerProfile, FarmerProfile, User
from app.schemas.schemas import (
    DemoLoginRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
)
from app.services.audit_service import log_audit
from app.services.demo_seed import seed_demo_data

router = APIRouter(tags=["Auth & Demo"])


def serialize_user(db: Session, user: User) -> dict:
    profile: dict = {}
    if user.role == ROLE_FARMER:
        fp = db.query(FarmerProfile).filter(FarmerProfile.user_id == user.id).first()
        if fp:
            profile = {
                "farm_group_name": fp.farm_group_name,
                "province": fp.province,
                "city": fp.city,
                "district": fp.district,
                "experience_years": fp.experience_years,
                "bio": fp.bio,
            }
    elif user.role == ROLE_BUYER:
        bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == user.id).first()
        if bp:
            profile = {
                "company_name": bp.company_name,
                "business_type": bp.business_type,
                "province": bp.province,
                "city": bp.city,
                "address": bp.address,
                "verified_status": bp.verified_status,
            }
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "phone": user.phone,
        "is_demo": user.is_demo,
        "profile": profile,
        "created_at": user.created_at.isoformat(),
    }


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email ini sudah terdaftar. Silakan gunakan email lain atau masuk.",
        )
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role=payload.role,
        phone=payload.phone,
        is_demo=False,
    )
    db.add(user)
    db.flush()

    if payload.role == ROLE_FARMER:
        db.add(
            FarmerProfile(
                user_id=user.id,
                farm_group_name=payload.farm_group_name or "Petani Mandiri",
                province=payload.province or "Jawa Barat",
                city=payload.city or "Bogor",
            )
        )
    else:
        db.add(
            BuyerProfile(
                user_id=user.id,
                company_name=payload.company_name or payload.full_name.strip(),
                province=payload.province or "DKI Jakarta",
                city=payload.city or "Jakarta",
            )
        )

    log_audit(db, action="USER_REGISTERED", entity_type="user", entity_id=user.id, user_id=user.id, details={"role": user.role})
    db.commit()
    token = create_access_token(subject=user.id, role=user.role, is_demo=False)
    return {"access_token": token, "token_type": "bearer", "user": serialize_user(db, user)}


@router.post("/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email, User.is_active.is_(True)).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email atau kata sandi tidak sesuai.",
        )
    token = create_access_token(subject=user.id, role=user.role, is_demo=user.is_demo)
    log_audit(db, action="USER_LOGIN", entity_type="user", entity_id=user.id, user_id=user.id)
    db.commit()
    return {"access_token": token, "token_type": "bearer", "user": serialize_user(db, user)}


@router.post("/auth/demo-login")
def demo_login(payload: DemoLoginRequest, db: Session = Depends(get_db)):
    seed_demo_data(db, force_reset=False)
    target_email = DEMO_FARMER_EMAIL if payload.role == ROLE_FARMER else DEMO_BUYER_EMAIL
    user = db.query(User).filter(User.email == target_email).first()
    if not user:
        seed_demo_data(db, force_reset=True)
        user = db.query(User).filter(User.email == target_email).first()
    if not user:
        raise HTTPException(status_code=500, detail="Akun demo tidak tersedia.")
    token = create_access_token(subject=user.id, role=user.role, is_demo=True)
    return {"access_token": token, "token_type": "bearer", "user": serialize_user(db, user)}


@router.get("/auth/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return serialize_user(db, current_user)


@router.patch("/auth/me")
def update_me(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        current_user.phone = payload.phone
    if current_user.role == ROLE_FARMER:
        fp = db.query(FarmerProfile).filter(FarmerProfile.user_id == current_user.id).first()
        if fp:
            if payload.farm_group_name is not None:
                fp.farm_group_name = payload.farm_group_name
            if payload.city is not None:
                fp.city = payload.city
            if payload.province is not None:
                fp.province = payload.province
            if payload.bio is not None:
                fp.bio = payload.bio
    elif current_user.role == ROLE_BUYER:
        bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == current_user.id).first()
        if bp:
            if payload.company_name is not None:
                bp.company_name = payload.company_name
            if payload.city is not None:
                bp.city = payload.city
            if payload.province is not None:
                bp.province = payload.province
    db.commit()
    return serialize_user(db, current_user)


@router.post("/demo/reset")
def reset_demo(db: Session = Depends(get_db)):
    result = seed_demo_data(db, force_reset=True)
    return {"message": "Dataset demo berhasil dikembalikan ke kondisi awal.", **result}
