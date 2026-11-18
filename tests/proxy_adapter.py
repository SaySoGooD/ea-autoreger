import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dotenv import load_dotenv

from adapter.proxy_adapter.inmemory_proxy_repository import InMemoryProxyRepository
from adapter.proxy_adapter.proxy_adapter_constants import SOCKS_SCHEMES
from adapter.proxy_adapter.proxy_checker import ProxyChecker
from application.dto.proxy_dto import ProxyDTO
from main.config import ROOT as PROJECT_ROOT
from main.config import Settings

load_dotenv(PROJECT_ROOT / ".env")


class ProxyAdapterTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.settings = Settings()
        self.repository = InMemoryProxyRepository(self.settings)
        self.checker = ProxyChecker(self.settings)

    def test_parse_socks5_line(self) -> None:
        proxy = self.repository._parse_proxy_line("socks5://user:pass@127.0.0.1:1080 DE")
        self.assertEqual(proxy.scheme, "socks5")
        self.assertEqual(proxy.host, "127.0.0.1")
        self.assertEqual(proxy.port, 1080)
        self.assertEqual(proxy.country, "DE")
        self.assertEqual(proxy.username, "user")
        self.assertEqual(proxy.password, "pass")

    def test_parse_socks5h_line(self) -> None:
        proxy = self.repository._parse_proxy_line("socks5h://127.0.0.1:1080 NL")
        self.assertEqual(proxy.scheme, "socks5h")
        self.assertIsNone(proxy.username)
        self.assertEqual(proxy.country, "NL")

    def test_parse_rejects_missing_country(self) -> None:
        with self.assertRaises(RuntimeError):
            self.repository._parse_proxy_line("socks5://127.0.0.1:1080")

    def test_parse_rejects_missing_port(self) -> None:
        with self.assertRaises(RuntimeError):
            self.repository._parse_proxy_line("socks5://127.0.0.1 DE")

    def test_parse_rejects_unsupported_scheme(self) -> None:
        with self.assertRaises(RuntimeError):
            self.repository._parse_proxy_line("ftp://127.0.0.1:1080 DE")

    def test_socks_roundtrip(self) -> None:
        raw = "socks5://user:p%40ss@10.0.0.1:1080 FR"
        proxy = self.repository._parse_proxy_line(raw)
        parsed = self.repository._parse_proxy_line(self.repository._format_proxy_line(proxy))
        self.assertEqual(parsed.scheme, "socks5")
        self.assertEqual(parsed.host, "10.0.0.1")
        self.assertEqual(parsed.port, 1080)
        self.assertEqual(parsed.country, "FR")
        self.assertEqual(parsed.username, "user")
        self.assertEqual(parsed.password, "p@ss")

    def test_validate_rejects_empty_host(self) -> None:
        proxy = ProxyDTO(host="", port=1080, country="DE", scheme="socks5")
        with self.assertRaises(RuntimeError):
            self.checker._validate_proxy(proxy)

    async def test_socks_proxy_works(self) -> None:
        self.repository.load_proxies()
        country = self.repository.list_countries()[0]
        proxy = await self.repository.acquire_proxy(country)
        self.assertIn(proxy.scheme, SOCKS_SCHEMES)
        self.assertEqual(proxy.country.upper(), country)
        await self.checker.check_proxy(proxy)


if __name__ == "__main__":
    unittest.main()
