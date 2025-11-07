import os
from fastapi import UploadFile, HTTPException
from PIL import Image
import uuid

# Directorio donde se guardarán las imágenes
IMAGES_DIR = "static/images"

# Crear directorio si no existe
os.makedirs(IMAGES_DIR, exist_ok=True)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

async def save_uploaded_file(upload_file: UploadFile) -> str:
    # Verificar extensión del archivo
    file_extension = upload_file.filename.split('.')[-1].lower()
    if file_extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400, 
            detail="Formato de archivo no permitido. Use: PNG, JPG, JPEG, GIF"
        )
    
    # Leer y verificar tamaño del archivo
    contents = await upload_file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail="Archivo demasiado grande. Máximo 10MB"
        )
    
    # Generar nombre único para el archivo
    filename = f"{uuid.uuid4()}.{file_extension}"
    file_path = os.path.join(IMAGES_DIR, filename)
    
    # Guardar archivo
    with open(file_path, "wb") as f:
        f.write(contents)
    
    # Opcional: Redimensionar imagen si es muy grande
    try:
        with Image.open(file_path) as img:
            if img.size[0] > 1200 or img.size[1] > 1200:
                img.thumbnail((1200, 1200))
                img.save(file_path, optimize=True, quality=85)
    except Exception as e:
        # Si hay error al procesar la imagen, eliminar el archivo
        os.remove(file_path)
        raise HTTPException(status_code=400, detail="Error al procesar la imagen")
    
    return f"/static/images/{filename}"