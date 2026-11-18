import re

CODE_RE = re.compile(r"(?:security code|verification code|код)[^\d]{0,80}(\d{6})", re.I)
FALLBACK_RE = re.compile(r"\b(\d{6})\b")
GRAPH_FOLDERS = ("inbox", "junkemail")
GRAPH_SNAPSHOT_FIELDS = "id,receivedDateTime"
GRAPH_LIST_FIELDS = "id,from,subject,receivedDateTime"
GRAPH_CUTOFF_SKEW_SECONDS = 15
GRAPH_PAGE_SIZE = "50"
MICROSOFT_TOKEN_URL = "https://login.microsoftonline.com/consumers/oauth2/v2.0/token"
MICROSOFT_GRAPH_SCOPE = "https://graph.microsoft.com/Mail.Read offline_access"
MICROSOFT_GRAPH_URL = "https://graph.microsoft.com/v1.0"
