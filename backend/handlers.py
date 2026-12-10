from http.server import BaseHTTPRequestHandler
import logging

import config
from multipart import parse_file 
from validators import validate, unique_name

def health(request: BaseHTTPRequestHandler):
    request.send_json({
        "success": True
    })
    
    
def upload(request: BaseHTTPRequestHandler):
    length = int(request.headers.get("Content-Length") or 0)
    if length > config.MAX_FILE_SIZE + 64 * 1024:  # запас на заголовки multipart
        logging.error(f"Завеликий запит ({length} байт)")
        request.send_json({"error": "Файл завеликий, максимум 5 МБ"}, 413)
        return
    
    body = request.rfile.read(length)

    original_filename, data = parse_file(request.headers.get("Content-Type", ""), body)

    if not original_filename or data is None:
        logging.error("Запит без файлу (поле file)")
        request.send_json({"error": "Файл не обрано"}, 400)
        return
    
    if error := validate(original_filename, data):
        logging.error(error)
        request.send_json({
            "error": error,
        }, 422)
        return
    
    filename = unique_name(original_filename)
    
    (config.IMAGES_DIR / filename).write_bytes(data)
    logging.info(f"Зображення {filename} завантажено (оригінал: {original_filename})")
    request.send_json({
        "filename": filename,
        "original_filename": original_filename,
        "url": f"/images/{filename}"
    }, 201)
    