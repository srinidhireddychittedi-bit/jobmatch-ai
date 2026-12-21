"""Give or take the administrator role. Only from the command line, on the server:

  uv run python -m jobmatch_ai.admin grant someone@example.com
  uv run python -m jobmatch_ai.admin revoke someone@example.com
  uv run python -m jobmatch_ai.admin list

No API request can do this. Registration and profile updates never touch users.is_admin,
so whoever can reach the database decides who is an administrator, not whoever can reach
the website. The account must exist already (register on the website first).
"""

import argparse
import sys

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import User


def set_admin(session: Session, email: str, is_admin: bool) -> bool:
    """False if there is no account with this email."""
    user = session.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))
    if user is None:
        return False
    user.is_admin = is_admin
    session.commit()
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m jobmatch_ai.admin",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("grant", "revoke"):
        commands.add_parser(name).add_argument("email")
    commands.add_parser("list")
    args = parser.parse_args(argv)

    from jobmatch_ai.db.session import get_engine  # after parsing: --help needs no database

    with Session(get_engine()) as session:
        if args.command == "list":
            admins = select(User.email).where(User.is_admin).order_by(User.email)
            for email in session.scalars(admins):
                print(email)
            return 0
        if not set_admin(session, args.email, args.command == "grant"):
            print("No account with this email.", file=sys.stderr)
            return 1
    print(f"{'granted' if args.command == 'grant' else 'revoked'}: {args.email}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
