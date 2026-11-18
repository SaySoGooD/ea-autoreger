from abc import ABC, abstractmethod


class IUserAgentGenerator(ABC):
    @abstractmethod
    def generate_user_agent(self) -> str: ...
