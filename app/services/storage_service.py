import os
import uuid
import cloudinary
import cloudinary.uploader
from flask import current_app
from werkzeug.utils import secure_filename


def is_cloudinary_enabled():
    cloud_name = os.environ.get("CLOUDINARY_CLOUD_NAME")
    api_key = os.environ.get("CLOUDINARY_API_KEY")
    api_secret = os.environ.get("CLOUDINARY_API_SECRET")
    if cloud_name and api_key and api_secret:
        cloudinary.config(
            cloud_name=cloud_name,
            api_key=api_key,
            api_secret=api_secret,
            secure=True,
        )
        return True
    return False


def upload_local_file_to_cloudinary(local_path, subfolder, public_id=None):
    """Uploads an already-generated local file (e.g. a ReportLab PDF) to Cloudinary and returns its secure URL."""
    filename = os.path.basename(local_path)
    if not is_cloudinary_enabled():
        return f"uploads/{subfolder}/{filename}"

    clean_id = public_id or os.path.splitext(filename)[0]
    result = cloudinary.uploader.upload(
        local_path,
        folder=f"js_private_property/{subfolder}",
        public_id=clean_id,
        resource_type="auto",
        overwrite=True,
    )
    try:
        os.remove(local_path)
    except OSError:
        pass
    return result["secure_url"]


def save_uploaded_file(file_obj, subfolder, prefix=None):
    """Saves an uploaded Flask FileStorage object to Cloudinary in production or local static/uploads in dev."""
    if not file_obj or not getattr(file_obj, "filename", ""):
        return None

    original_name = secure_filename(file_obj.filename)
    if not original_name:
        return None

    name_root, ext = os.path.splitext(original_name)
    unique_tag = uuid.uuid4().hex[:6]

    if prefix:
        clean_prefix = secure_filename(prefix.strip().replace(" ", "_"))
        base_name = f"{clean_prefix}_{unique_tag}"
    else:
        base_name = f"{name_root}_{unique_tag}"

    if is_cloudinary_enabled():
        result = cloudinary.uploader.upload(
            file_obj,
            folder=f"js_private_property/{subfolder}",
            public_id=base_name,
            resource_type="auto",
            overwrite=True,
        )
        return result["secure_url"]

    target_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder)
    os.makedirs(target_dir, exist_ok=True)
    final_filename = f"{base_name}{ext}"
    file_obj.save(os.path.join(target_dir, final_filename))
    return f"uploads/{subfolder}/{final_filename}"