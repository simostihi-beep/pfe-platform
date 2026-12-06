"""Service métier pour la gestion des utilisateurs (administration)."""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_password_hash
from app.models.user import User, UserRole
from app.schemas.user import UserCreate


class UserService:
    @staticmethod
    def create(db: Session, data: UserCreate) -> User:
        if db.query(User).filter(User.email == data.email).first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Un utilisateur avec cet email existe déjà.",
            )
        user = User(
            email=data.email,
            full_name=data.full_name,
            role=data.role,
            password_hash=get_password_hash(data.password),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def list(db: Session, role: UserRole | None = None) -> list[User]:
        query = db.query(User)
        if role:
            query = query.filter(User.role == role)
        return query.order_by(User.full_name).all()

    @staticmethod
    def ensure_admin(db: Session, email: str, password: str, full_name: str) -> bool:
        """Crée le premier administrateur s'il n'existe pas. Renvoie True si créé."""
        if db.query(User).filter(User.email == email).first():
            return False
        UserService.create(
            db,
            UserCreate(
                email=email,
                full_name=full_name,
                role=UserRole.ADMIN,
                password=password,
            ),
        )
        return True
