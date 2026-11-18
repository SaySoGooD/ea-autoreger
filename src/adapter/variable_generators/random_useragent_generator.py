import secrets

from adapter.variable_generators.variable_data_constants import (
    CHROME_OS,
    CHROME_VERSION_MAX,
    CHROME_VERSION_MIN,
    EDGE_OS,
    EDGE_VERSION_MAX,
    EDGE_VERSION_MIN,
    FIREFOX_OS,
    FIREFOX_VERSION_MAX,
    FIREFOX_VERSION_MIN,
)
from application.interfaces.i_useragent_generator import IUserAgentGenerator


class RandomUserAgentGenerator(IUserAgentGenerator):
    def generate_user_agent(self) -> str:
        return secrets.choice((self._chrome_user_agent, self._firefox_user_agent, self._edge_user_agent))()

    def _chrome_user_agent(self) -> str:
        version = secrets.choice(range(CHROME_VERSION_MIN, CHROME_VERSION_MAX + 1))
        return (
            f"Mozilla/5.0 ({secrets.choice(CHROME_OS)}) AppleWebKit/537.36 (KHTML, like Gecko) "
            f"Chrome/{version}.0.0.0 Safari/537.36"
        )

    def _firefox_user_agent(self) -> str:
        version = secrets.choice(range(FIREFOX_VERSION_MIN, FIREFOX_VERSION_MAX + 1))
        return (
            f"Mozilla/5.0 ({secrets.choice(FIREFOX_OS)}; rv:{version}.0) "
            f"Gecko/20100101 Firefox/{version}.0"
        )

    def _edge_user_agent(self) -> str:
        version = secrets.choice(range(EDGE_VERSION_MIN, EDGE_VERSION_MAX + 1))
        return (
            f"Mozilla/5.0 ({EDGE_OS}) AppleWebKit/537.36 (KHTML, like Gecko) "
            f"Chrome/{version}.0.0.0 Safari/537.36 Edg/{version}.0.0.0"
        )
