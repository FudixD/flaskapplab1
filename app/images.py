import os
import uuid

from flask import current_app
from PIL import Image, ImageOps

ALLOWED_FORMATS = ("PNG", "JPEG", "WEBP")


class InvalidImage(ValueError):
    pass


def check_image(stream):
    try:
        with Image.open(stream, formats=ALLOWED_FORMATS) as image:
            image.verify()
    except Exception as error:
        raise InvalidImage("Файл не є коректним зображенням PNG, JPG або WEBP.") from error
    finally:
        stream.seek(0)


def save_image(stream, folder, max_size, square=False):
    try:
        with Image.open(stream, formats=ALLOWED_FORMATS) as source:
            image = ImageOps.exif_transpose(source).convert("RGBA")
    except Exception as error:
        raise InvalidImage("Не вдалося обробити зображення.") from error

    if square:
        image = ImageOps.fit(image, (max_size, max_size))
    else:
        image.thumbnail((max_size, max_size))

    background = Image.new("RGB", image.size, "white")
    background.paste(image, mask=image.getchannel("A"))

    target = os.path.join(current_app.config["UPLOAD_FOLDER"], folder)
    os.makedirs(target, exist_ok=True)
    name = f"{folder}/{uuid.uuid4().hex}.jpg"
    background.save(os.path.join(current_app.config["UPLOAD_FOLDER"], name), "JPEG", quality=85)
    return name


def delete_image(name):
    if not name:
        return
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], name)
    if os.path.isfile(path):
        os.remove(path)
