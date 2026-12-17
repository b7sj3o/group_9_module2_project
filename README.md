# Сервер зображень (М2, проєкт)

Завантажив картинку → отримав пряме посилання → поділився. Python `http.server` (лише API),
Nginx (сайт, картинки, проксі на API), PostgreSQL, усе в Docker Compose.

## Запуск

Потрібен Docker Desktop (або Docker Engine з плагіном compose).

```bash
cp .env.example .env          # і змінити POSTGRES_PASSWORD
docker compose up --build -d
```

Відкрити http://localhost. Зупинити: `docker compose down` (з `-v` разом із базою).

## Маршрути

| Адреса | Хто відповідає | Що |
|---|---|---|
| `/` | Nginx, `frontend/index.html` | форма завантаження, посилання і прев'ю |
| `/images-list?page=N` | Nginx, `frontend/images-list.html` | таблиця по 10, кнопка «Видалити» |
| `/images/<файл>` | Nginx, тека `images/` | сама картинка |
| `POST /api/upload` | backend | multipart, поле `file` → `201 {"id", "filename", "original_name", "url"}`; помилки `400`/`413`/`422` `{"error"}` |
| `GET /api/images?page=N` | backend | `{"items", "page", "pages", "total"}`, новіші першими |
| `DELETE /api/images/<id>` | backend | `{"deleted": id}`: рядок у БД і файл; `404`, якщо нема |
| `GET /api/health` | backend | `{"success": true}` |

Обмеження: `.jpg/.jpeg/.png/.gif`, до 5 МБ, Pillow перевіряє, що це справді картинка.
Лог: `logs/app.log`, формат `[2026-12-17 19:20:34] INFO: ...`.

## Бекапи

Автоматично: сервіс `backup` у `compose.yml` раз на годину (`INTERVAL`) робить дамп у `backups/`
і лишає 24 найсвіжіші (`KEEP`).

Вручну (Git Bash / Linux, з кореня проєкту):

```bash
./backups/backup.sh                                     # backups/backup_YYYY-MM-DD_HHMMSS.sql
./backups/restore.sh backup_2026-12-17_193000.sql       # без аргументу покаже останні бекапи
```

Бекап — лише база. Самі картинки лежать у `images/`: їх копіювати окремо.

## Структура

```
backend/        Python, лише API (JSON): main.py (роутер, сервер), handlers.py, db.py,
                validators.py, multipart.py, config.py
frontend/       сторінки й статика, віддає Nginx
db/init.sql     таблиця images (виконується при першому старті postgres)
backups/        backup.sh, restore.sh, auto_backup.sh (сервіс backup)
nginx.conf      / -> frontend/, /api/ -> backend:8000, /images/ -> тека images/
compose.yml     backend + nginx (порт 80) + postgres + backup
Dockerfile      python:3.12-slim + uv, лише backend/
```
