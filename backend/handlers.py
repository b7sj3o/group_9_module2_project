from http.server import BaseHTTPRequestHandler
import logging
import math
from urllib.parse import parse_qs, urlparse

import config
import db
from multipart import parse_file 
from validators import validate, unique_name, extract_extension

def health(request: BaseHTTPRequestHandler):
    request.send_json({
        "success": True
    })
    
    
def upload(request: BaseHTTPRequestHandler):
    length = int(request.headers.get("Content-Length") or 0)
    if length > config.MAX_FILE_SIZE + 64 * 1024:  # запас на заголовки multipart
        logging.error(f"Завеликий запит ({length} байт)")
        request.send_json({"error": f"Файл завеликий, максимум {config.MAX_FILE_SIZE / 1024 / 1024:.1f} МБ"}, 413)
        return
    
    body = request.rfile.read(length)

    original_name, data = parse_file(request.headers.get("Content-Type", ""), body)

    if not original_name or data is None:
        logging.error("Запит без файлу (поле file)")
        request.send_json({"error": "Файл не обрано"}, 400)
        return
    
    if error := validate(original_name, data):
        logging.error(error)
        request.send_json({
            "error": error,
        }, 422)
        return
    
    filename = unique_name(original_name)
    path = config.IMAGES_DIR / filename
    path.write_bytes(data)
    
    try:
        image_id = db.insert_image(
            filename,
            original_name,
            len(data),
            extract_extension(filename)
        )
    except Exception as e:
        path.unlink(missing_ok=True)
        logging.error(f"Помилка БД для {filename}: {e}")
        request.send_json({"error": "Помилка бази даних"}, 500)
        return
    
    logging.info(f"Зображення {filename} завантажено (оригінал: {original_name})")
    request.send_json({
        "id": image_id,
        "filename": filename,
        "original_name": original_name,
        "url": f"/images/{filename}"
    }, 201)
    
    

def list_images(request: BaseHTTPRequestHandler):
    page = _page_from(request.path)
    rows, total = db.fetch_page(page)
    request.send_json({
        "items": [_image_json(row) for row in rows],
        "page": page,
        "pages": max(1, math.ceil(total / config.PER_PAGE)),
        "total": total,
    })


def delete_image(request: BaseHTTPRequestHandler, image_id: str):
    image_id = int(image_id)
    filename = db.delete_image(image_id)
    
    if filename is None:
        request.send_json({
            "error": f"Зображення #{image_id} не знайдено",
        }, 404)
        return
    
    (config.IMAGES_DIR / filename).unlink(missing_ok=True)
    logging.info(f"Зображення '{filename}' видалено")
    request.send_json({
        "deleted": image_id
    })
    


def _image_json(row: dict) -> dict:
    """Рядок БД -> поля, які чекає list.js."""
    return {
        "id": row["id"],
        "filename": row["filename"],
        "original_name": row["original_name"],
        "size_kb": round(row["size"] / 1024, 1),
        "upload_time": f"{row['upload_time']:%Y-%m-%d %H:%M:%S}",  # datetime у JSON сам не піде
        "file_type": row["file_type"],
        "url": f"/images/{row['filename']}",
    }


def _page_from(path: str) -> int:
    """?page=2 -> 2; нема, 0, abc -> 1."""
    raw = parse_qs(urlparse(path).query).get("page", ["1"])[0]
    return max(1, int(raw)) if raw.isdigit() else 1