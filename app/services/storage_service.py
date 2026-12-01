import os
import uuid
from werkzeug.utils import secure_filename
from flask import current_app

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "pdf"}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def save_uploaded_file(file_storage, subfolder="properties", prefix=None):
    if not file_storage or not file_storage.filename:
        return None
    if not allowed_file(file_storage.filename):
        return None

    ext = file_storage.filename.rsplit(".", 1)[1].lower()
    short_id = uuid.uuid4().hex[:6]

    if prefix:
        clean_prefix = secure_filename(prefix.strip().replace(" ", "_"))
        safe_name = f"{clean_prefix}_{short_id}.{ext}"
    else:
        safe_name = f"{uuid.uuid4().hex}.{ext}"

    target_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder)
    os.makedirs(target_dir, exist_ok=True)

    file_path = os.path.join(target_dir, safe_name)
    file_storage.save(file_path)

    return f"uploads/{subfolder}/{safe_name}"