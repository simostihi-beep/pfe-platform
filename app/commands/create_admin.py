"""
Création du premier administrateur (bootstrap), idempotente.

Usage : ADMIN_EMAIL=... ADMIN_PASSWORD=... python -m app.commands.create_admin
"""

import os
import sys

from app.core.database import SessionLocal
from app.services.user_service import UserService


def main() -> int:
    email = os.environ.get("ADMIN_EMAIL")
    password = os.environ.get("ADMIN_PASSWORD")
    full_name = os.environ.get("ADMIN_FULL_NAME", "Administrateur")
    if not email or not password:
        print("ADMIN_EMAIL et ADMIN_PASSWORD sont requis", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        created = UserService.ensure_admin(db, email, password, full_name)
    print(f"Administrateur {email} {'créé' if created else 'déjà présent'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
