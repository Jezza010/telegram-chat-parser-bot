import os
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def safe_delete_file(file_path: str) -> bool:
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
            logger.debug(f"Deleted file: {file_path}")
            return True
    except Exception as e:
        logger.error(f"Error deleting file {file_path}: {e}")
    return False


def ensure_utf8(text: str) -> str:
    if isinstance(text, bytes):
        try:
            return text.decode('utf-8')
        except UnicodeDecodeError:
            try:
                return text.decode('utf-8', errors='replace')
            except Exception:
                return text.decode('latin-1', errors='replace')
    return str(text)


def get_file_extension(filename: str) -> str:
    return Path(filename).suffix.lower()


def validate_file_format(filename: str, supported_formats: list) -> bool:
    ext = get_file_extension(filename)
    return ext in supported_formats


def format_file_size(size_bytes: int) -> str:
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} TB"
