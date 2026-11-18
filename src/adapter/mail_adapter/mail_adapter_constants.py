import re

CODE_RE = re.compile(r"(?:security code|verification code|код)[^\d]{0,80}(\d{6})", re.I)
FALLBACK_RE = re.compile(r"\b(\d{6})\b")
FOLDERS = ("INBOX", "Spam", "Junk")
IMAP_SOCKET_TIMEOUT = 30
