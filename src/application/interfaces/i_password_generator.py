from abc import ABC, abstractmethod


class IPasswordGenerator(ABC):
    """EA password: 8-16 chars with at least one uppercase letter, one lowercase letter and one digit."""

    @abstractmethod
    def generate_password(self, *names: str) -> str:
        """Return a password of 8-16 characters. Special characters are allowed but not required.

        Must not equal the login or contain the login or any given name.
        """
