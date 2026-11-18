# ea-autoreger

Регистрация EA Origin без браузера. Вход — файлы в `data/` и `.env`. Выход — Excel, логи и JSON-сессии.

```
__main__.py
src/                 код
data/                вход, Excel, сессии
logs/                логи
.env                 таймауты, воркеры, NodeMaven
```

## Вход

### Почты — `data/emails.txt`

Одна строка — один ящик:

```
email|password|refresh_token|client_id
```

Пример: `data/emails_example.txt`.

Outlook / Hotmail / Live: код из письма читается через Microsoft Graph по `refresh_token` и `client_id`. IMAP-пароль в строке не используется для Outlook.

Берётся каждая почта, которой ещё нет в Excel со статусом `registered`. Уже зарегистрированные пропускаются.

### Прокси

Либо файл, либо NodeMaven. Если в `.env` заданы `EA_NODEMAVEN_USERNAME` и `EA_NODEMAVEN_PASSWORD`, файл прокси не читается.

**Файл** `data/proxies.txt` — одноразовые прокси:

```
scheme://user:pass@host:port COUNTRY
```

Схемы: `http`, `https`, `socks5`, `socks5h`. `COUNTRY` — ISO-код, уходит в форму EA. Без логина: `http://host:8080 DE`.

Пример: `data/input_proxy_example.txt`. Успешный прокси из файла удаляется.

**NodeMaven** — ротация. На попытку новый `sid` (новый IP), страна из списка. Внутри одной попытки IP не меняется.

```
EA_NODEMAVEN_USERNAME=...
EA_NODEMAVEN_PASSWORD=...
EA_NODEMAVEN_COUNTRY=DE,FR,GB,IT,ES,NL,PL
EA_NODEMAVEN_SCHEME=http
EA_NODEMAVEN_TYPE=residential
```

`EA_NODEMAVEN_SCHEME`: `http` (порт 8080) или `socks5` (1080). Для mobile: `EA_NODEMAVEN_TYPE=mobile`.

На почту до 3 попыток, на каждую — другая страна из списка.

### `.env`

| Переменная | Смысл |
|---|---|
| `EA_TIMEOUT` | HTTP к EA и проверка прокси, секунды |
| `EA_IMAP_TIMEOUT` | ожидание письма с кодом, секунды |
| `EA_IMAP_POLL` | пауза между опросами ящика, секунды |
| `EA_WORKERS` | сколько почт регистрировать одновременно, минимум 1 |

### CLI

```bash
uv run python __main__.py
uv run python __main__.py MyOriginId Qwerty12345
```

Без аргументов Origin ID и пароль генерируются. С аргументами те же ID и пароль идут на **все** почты в этом запуске.

## Выход

### Excel — `data/result_emails.xlsx`

Три листа. Файл создаётся сам, строки дописываются к старым.

| Лист | Что |
|---|---|
| `input` | копия входных почт: `email`, `password`, `token`, `client_id` |
| `results` | успешные регистрации |
| `errors` | только ошибки |

`results` и `errors`:

| Колонка | Что |
|---|---|
| `email address` | почта из входа |
| `ea password` | пароль EA |
| `email password` | пароль почты из дампа |
| `origin id` | логин EA |
| `proxy` | `host:port` |
| `country` | страна попытки |
| `status` | `registered` или текст ошибки |
| `error` | тот же текст ошибки, пусто при успехе |
| `time` | локальное время строки `YYYY-MM-DD HH:MM:SS` |

Логин и пароль пишутся и в Excel, и в лог строкой `registered origin_id=... password=...`.

### Сессии — `data/sessions/`

Один JSON на почту: `data/sessions/<email>.json`. Куки, URL, user-agent, прокси. Пишется в конце каждой попытки и ещё раз перед ожиданием кода.

### Логи — `logs/`

| Файл | Что |
|---|---|
| `http_register.log` | ход регистрации, в консоль дублируется |
| `http_register.jsonl` | HTTP-запросы; пароль и код из письма скрыты |

## Запуск

Python 3.12+ и [uv](https://docs.astral.sh/uv/).

```bash
uv sync
copy data\emails_example.txt data\emails.txt
copy data\input_proxy_example.txt data\proxies.txt
uv run python __main__.py
```

Docker:

```bash
docker compose run --rm ea-autoreger
```

`data` и `logs` монтируются с хоста, `.env` читается через `env_file`.
