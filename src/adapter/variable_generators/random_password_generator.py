import secrets
import string

from adapter.variable_generators.variable_data_constants import (
    NAME_MIN_LENGTH,
    PASSWORD_ATTEMPTS,
    PASSWORD_MAX_LENGTH,
    PASSWORD_MIN_LENGTH,
    POOL,
)
from application.interfaces.i_password_generator import IPasswordGenerator


class RandomPasswordGenerator(IPasswordGenerator):
    def generate_password(self, *names: str) -> str:
        for _ in range(PASSWORD_ATTEMPTS):
            length = secrets.choice(range(PASSWORD_MIN_LENGTH, PASSWORD_MAX_LENGTH + 1))
            chars = [
                secrets.choice(string.ascii_uppercase),
                secrets.choice(string.ascii_lowercase),
                secrets.choice(string.digits),
            ]
            chars.extend(secrets.choice(POOL) for _ in range(length - 3))
            secrets.SystemRandom().shuffle(chars)
            password = "".join(chars)
            if not self._is_blocked(password, names):
                return password
        raise RuntimeError("password_generate_failed")

    def _is_blocked(self, password: str, names: tuple[str, ...]) -> bool:
        low = password.lower()
        for name in names:
            token = "".join(ch for ch in name.lower() if ch.isalnum())
            if len(token) < NAME_MIN_LENGTH:
                continue
            if token == low or token in low:
                return True
        return False
