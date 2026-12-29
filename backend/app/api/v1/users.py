from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_actor
from app.core.database import get_db
from app.core.security import Actor
from app.models.user import User, UserRole
from app.schemas.auth import UserResponse
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/users", tags=["users"])


class RoleUpdateRequest(BaseModel):
    role: UserRole


def _require_admin(actor: Actor = Depends(get_current_actor)) -> Actor:
    if actor.actor_type != "human" or actor.role_or_scopes != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a human admin can manage users.",
        )
    return actor


@router.get("", response_model=list[UserResponse])
def list_users(
    db: Session = Depends(get_db),
    _actor: Actor = Depends(_require_admin),
) -> list[User]:
    return db.query(User).order_by(User.created_at).all()


@router.patch("/{user_id}/role", response_model=UserResponse)
def update_role(
    user_id: UUID,
    payload: RoleUpdateRequest,
    db: Session = Depends(get_db),
    actor: Actor = Depends(_require_admin),
) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user.id == actor.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Admins cannot change their own role.",
        )
    previous = user.role
    user.role = payload.role.value
    record_audit_log(
        db,
        actor,
        action="user.role_changed",
        resource_type="user",
        resource_id=user.id,
        payload_json={"from": previous, "to": user.role},
    )
    db.commit()
    db.refresh(user)
    return user
