# Gene - Dec, 17, 2026: CLI recovery script to reset a staff or Super Admin password and revoke active sessions
import argparse
import getpass
import os
from pathlib import Path
import sys

# Add backend/ to sys.path so imports work from any directory
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.auth import hash_password
from app.database import db_session
from app.init_db import initialize_database
from app.models.schemas import MIN_PASSWORD_LENGTH


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Reset a myFLO Help Center user password, re-activate the account, and revoke active sessions."
    )
    parser.add_argument("email", help="Username or email address of the account to recover")
    args = parser.parse_args()

    target_email = (args.email or "").strip().lower()
    if not target_email:
        raise SystemExit("Error: email/username cannot be empty.")

    new_password = os.environ.get("MYFLO_NEW_PASSWORD", "")
    if not new_password:
        pw1 = getpass.getpass("New password (min 8 chars): ")
        pw2 = getpass.getpass("Confirm new password: ")
        if pw1 != pw2:
            raise SystemExit("Error: passwords do not match.")
        new_password = pw1

    if len(new_password) < MIN_PASSWORD_LENGTH or not new_password.strip():
        raise SystemExit(f"Error: password must be at least {MIN_PASSWORD_LENGTH} non-whitespace characters.")
    if len(new_password) > 128:
        raise SystemExit("Error: password must be 128 characters or fewer.")

    initialize_database(seed_welcome=False)
    with db_session() as conn:
        row = conn.execute(
            "SELECT id, email FROM users WHERE LOWER(email) = ?",
            (target_email,),
        ).fetchone()
        if not row:
            raise SystemExit(f"Error: user '{target_email}' not found.")

        conn.execute(
            """
            UPDATE users
            SET password_hash = ?,
                is_active = 1,
                token_version = COALESCE(token_version, 1) + 1
            WHERE id = ?
            """,
            (hash_password(new_password), row["id"]),
        )
        conn.execute(
            "DELETE FROM password_reset_tokens WHERE user_id = ? AND used_at IS NULL",
            (row["id"],),
        )
        print(f"Password updated and active sessions revoked for {row['email']}.")


if __name__ == "__main__":
    main()
