import string

LETTERS = string.ascii_letters
BODY = string.ascii_letters + string.digits + "-_"
LOGIN_MIN_LENGTH = 4
LOGIN_MAX_LENGTH = 16

SPECIAL = "!@#$%^&*-_"
POOL = string.ascii_letters + string.digits + SPECIAL
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 16
PASSWORD_ATTEMPTS = 32
NAME_MIN_LENGTH = 3

BIRTH_AGE_MIN = 21
BIRTH_AGE_MAX = 90

FIREFOX_VERSION_MIN = 153
FIREFOX_VERSION_MAX = 160
CHROME_VERSION_MIN = 150
CHROME_VERSION_MAX = 157
EDGE_VERSION_MIN = 150
EDGE_VERSION_MAX = 157

CHROME_OS = (
    "Windows NT 10.0; Win64; x64",
    "Macintosh; Intel Mac OS X 10_15_7",
    "X11; Linux x86_64",
)
FIREFOX_OS = (
    "Windows NT 10.0; Win64; x64",
    "Macintosh; Intel Mac OS X 10.15",
    "X11; Linux x86_64",
)
EDGE_OS = "Windows NT 10.0; Win64; x64"
