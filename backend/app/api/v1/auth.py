from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.models.audit_log import AuditActorType, AuditStatus
from app.models.user import User, UserRole
from app.schemas.auth import (
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user(
    payload: UserRegisterRequest,
    db: Session = Depends(get_db),
) -> User:
    """Register a human user. The first registered user defaults to admin; subsequent users default to operator."""
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )

    is_first_user = db.query(User.id).first() is None
    if is_first_user:
        assigned_role = (
            payload.role.value if payload.role is not None else UserRole.ADMIN.value
        )
    else:
        if payload.role == UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Self-registration as admin is not permitted once an admin exists.",
            )
        assigned_role = (
            payload.role.value
            if payload.role is not None
            else UserRole.OPERATOR.value
        )

    user = User(
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=assigned_role,
        is_active=True,
    )
    db.add(user)
    db.flush()
    record_audit_log(
        db,
        actor=None,
        action="user.registered",
        resource_type="user",
        resource_id=user.id,
        status=AuditStatus.SUCCESS.value,
        payload_json={"email": user.email, "role": user.role},
        actor_type=AuditActorType.HUMAN.value,
        actor_id=user.id,
        actor_name=user.full_name,
    )
    db.commit()
    db.refresh(user)
    return user


@router.post(
    "/login",
    response_model=TokenResponse,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": UserLoginRequest.model_json_schema()
                },
                "application/x-www-form-urlencoded": {
                    "schema": {
                        "type": "object",
                        "properties": {
                            "username": {"type": "string"},
                            "password": {"type": "string"},
                        },
                        "required": ["username", "password"],
                    }
                },
            },
        }
    },
)
async def login(
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate a human user via JSON or OAuth2 form data and issue a JWT."""
    content_type = request.headers.get("content-type", "").lower()
    if "application/x-www-form-urlencoded" in content_type or "multipart/form-data" in content_type:
        form = await request.form()
        raw_email = str(form.get("username") or form.get("email") or "")
        raw_password = str(form.get("password") or "")
        try:
            credentials = UserLoginRequest(email=raw_email, password=raw_password)
        except ValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=exc.errors(),
            ) from exc
    else:
        try:
            body = await request.json()
            credentials = UserLoginRequest.model_validate(body)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid JSON login payload.",
            ) from exc

    user = db.query(User).filter(User.email == credentials.email).first()
    if (
        user is None
        or not user.is_active
        or not verify_password(credentials.password, user.hashed_password)
    ):
        record_audit_log(
            db,
            actor=None,
            action="auth.login_failed",
            resource_type="user",
            resource_id=user.id if user is not None else None,
            status=AuditStatus.DENIED.value,
            payload_json={"email": credentials.email},
            actor_type=AuditActorType.HUMAN.value,
            actor_id=user.id if user is not None else None,
            actor_name=user.full_name if user is not None else credentials.email,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(
        subject=user.id, extra_claims={"role": user.role}
    )
    record_audit_log(
        db,
        actor=None,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
        status=AuditStatus.SUCCESS.value,
        payload_json={"email": user.email},
        actor_type=AuditActorType.HUMAN.value,
        actor_id=user.id,
        actor_name=user.full_name,
        commit=True,
    )
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user),
    )
