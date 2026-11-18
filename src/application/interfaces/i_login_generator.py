from abc import ABC, abstractmethod


class ILoginGenerator(ABC):
    """EA Origin ID: 4-16 chars. Latin letters, digits, hyphen and underscore only."""

    @abstractmethod
    def generate_login(self) -> str:
        """Return a nickname of 4-16 characters from [A-Za-z0-9_-]. No spaces or other symbols."""
