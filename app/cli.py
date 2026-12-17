"""Cria (ou promove) um administrador.

Uso: python -m app.cli create-admin --name "Ana" --email ana@exemplo.com
A senha é pedida no terminal, para não ficar no histórico do shell.
"""

import argparse
import getpass

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Role, User
from app.security import hash_password


def create_admin(name: str, email: str, password: str) -> User:
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email.lower()))
        if user is None:
            user = User(name=name, email=email.lower(), password_hash=hash_password(password))
            db.add(user)
        user.role = Role.admin
        db.commit()
        db.refresh(user)
        return user


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    admin = sub.add_parser("create-admin")
    admin.add_argument("--name", required=True)
    admin.add_argument("--email", required=True)
    args = parser.parse_args()

    password = getpass.getpass("Senha (mín. 8 caracteres): ")
    if len(password) < 8:
        parser.error("a senha precisa ter pelo menos 8 caracteres")
    user = create_admin(args.name, args.email, password)
    print(f"Administrador pronto: {user.email} (id {user.id})")


if __name__ == "__main__":
    main()
