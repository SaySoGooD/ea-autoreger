import secrets

from adapter.variable_generators.variable_data_constants import BODY, LETTERS, LOGIN_MAX_LENGTH, LOGIN_MIN_LENGTH
from application.interfaces.i_login_generator import ILoginGenerator


class RandomLoginGenerator(ILoginGenerator):
    def generate_login(self) -> str:
        size = secrets.choice(range(LOGIN_MIN_LENGTH, LOGIN_MAX_LENGTH + 1))
        chars = [secrets.choice(LETTERS)]
        chars.extend(secrets.choice(BODY) for _ in range(size - 1))
        return "".join(chars)
