"""Crea un usuario propio: python -m app.create_user persona@ejemplo.com"""

import argparse
import getpass
import sys

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import SessionLocal, check_migrations
from app.models import Incident, Reading, Sensor  # noqa: F401
from app.models.user import Role, User

MIN_PASSWORD_LENGTH = 12


def create_user(db: Session, email: str, password: str, role: Role) -> User:
    try:
        email = TypeAdapter(EmailStr).validate_python(email)
    except ValidationError:
        raise ValueError("El email no es válido.") from None

    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(
            "La contraseña debe tener al menos "
            f"{MIN_PASSWORD_LENGTH} caracteres."
        )

    if db.query(User.id).filter(User.email == email).first():
        raise ValueError(f"Ya existe un usuario con el email {email}.")

    user = User(
        email=email,
        hashed_password=hash_password(password),
        role=role,
    )
    db.add(user)
    db.commit()

    return user


def main() -> None:
    parser = argparse.ArgumentParser(description="Crea un usuario.")
    parser.add_argument("email")
    parser.add_argument(
        "--role",
        choices=[role.value for role in Role],
        default=Role.ADMIN.value,
        help="ADMIN (por defecto) o VIEWER, de solo lectura.",
    )
    args = parser.parse_args()

    # Se pide por teclado para que no quede en el historial de la terminal.
    password = getpass.getpass("Contraseña: ")

    if password != getpass.getpass("Repetir contraseña: "):
        sys.exit("Las contraseñas no coinciden.")

    try:
        check_migrations()

        with SessionLocal() as db:
            user = create_user(db, args.email, password, Role(args.role))
            print(f"Usuario creado: {user.email} ({user.role.value})")
    except (RuntimeError, ValueError) as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
