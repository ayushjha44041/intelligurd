"""Create the first administrator: python -m app.cli create-admin EMAIL "Full Name" """

import argparse
import getpass
import os
import sys

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select

from app import schemas
from app.core.permissions import ADMIN
from app.core.security import hash_password
from app.database.session import get_sessionmaker
from app.models import Role, User
from app.services import audit


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["create-admin"])
    parser.add_argument("email")
    parser.add_argument("full_name")
    args = parser.parse_args()
    password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Password (12+ characters): ")
    try:
        email = TypeAdapter(schemas.Email).validate_python(args.email)
        name = TypeAdapter(schemas.Name).validate_python(args.full_name)
        TypeAdapter(schemas.Password).validate_python(password)
    except ValidationError as error:
        sys.exit("; ".join(e["msg"] for e in error.errors()))

    with get_sessionmaker()() as db:
        if db.scalar(select(User.id).where(User.email == email)):
            sys.exit("A user with that email already exists.")
        user = User(
            email=email,
            full_name=name,
            password_hash=hash_password(password),
            role=db.scalar(select(Role).where(Role.name == ADMIN)),
        )
        db.add(user)
        db.flush()
        audit.record(db, None, "users.admin_bootstrapped", user.id)
        db.commit()
    print(f"Administrator {email} created.")


if __name__ == "__main__":
    main()
