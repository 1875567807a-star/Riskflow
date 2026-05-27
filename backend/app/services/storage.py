import shutil
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile


def save_upload_file(upload_file: UploadFile, target_dir: Path) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    suffix = Path(upload_file.filename or "").suffix.lower() or ".jpg"
    file_name = f"{datetime.utcnow():%Y%m%d%H%M%S}_{uuid4().hex}{suffix}"
    target_path = target_dir / file_name
    with target_path.open("wb") as buffer:
        shutil.copyfileobj(upload_file.file, buffer)
    return target_path
