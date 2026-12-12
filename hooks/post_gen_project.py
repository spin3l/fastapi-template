"""Drop the files of the sign-in method not chosen, create a local .env, print next steps."""

import pathlib
import secrets
import shutil
import subprocess
import sys

PASSWORD = bool("{{ cookiecutter.__password }}")
GOOGLE = bool("{{ cookiecutter.__google }}")

# Files (or directories) that only one sign-in method uses.
PASSWORD_ONLY = [
    "app/auth/application/password_login.py",
    "app/auth/application/ports/attempt_repository.py",
    "app/auth/application/ports/password_hasher.py",
    "app/auth/infrastructure/http/password_routes.py",
    "app/auth/infrastructure/persistence/sqlalchemy_attempt_repository.py",
    "app/auth/infrastructure/security/password_hasher.py",
    "tests/test_password_login.py",
]
GOOGLE_ONLY = [
    "app/auth/application/google_login.py",
    "app/auth/application/ports/google_oauth.py",
    "app/auth/infrastructure/google",
    "app/auth/infrastructure/http/google_routes.py",
    "tests/test_google_login.py",
]

for keep, paths in ((PASSWORD, PASSWORD_ONLY), (GOOGLE, GOOGLE_ONLY)):
    if keep:
        continue
    for name in paths:
        path = pathlib.Path(name)
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()

# Every package's __init__.py re-exports its modules (scripts/reexports.py). Generated, not
# templated, since which modules exist depends on the answers. The script needs Python 3.12+.
reexports = ["scripts/reexports.py"]
if sys.version_info >= (3, 12):
    subprocess.run([sys.executable, *reexports], check=True, stdout=subprocess.DEVNULL)
else:
    subprocess.run(
        ["uv", "run", "--no-project", "--python", "3.13", "python", *reexports],
        check=True,
        stdout=subprocess.DEVNULL,
    )

example = pathlib.Path(".env.example")
env = pathlib.Path(".env")

if not env.exists():
    lines = [
        f"JWT_SECRET={secrets.token_hex(32)}" if line.startswith("JWT_SECRET=") else line
        for line in example.read_text().splitlines()
    ]
    env.write_text("\n".join(lines) + "\n")

settings = "CONFIGCAT_SDK and GOOGLE_*" if GOOGLE else "CONFIGCAT_SDK"
print(
    f"""
Created {{ cookiecutter.project_slug }}/ (.env generated with a random JWT_SECRET).

Next steps:
  cd {{ cookiecutter.project_slug }}
  git init && uv sync && make hooks
  # set {settings} in .env
  make db && make migrate && make dev     # http://localhost:8000/docs
"""
)
