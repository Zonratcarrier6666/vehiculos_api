from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from datetime import datetime, timedelta
import pyodbc
import os
import hashlib
from dotenv import load_dotenv
from pydantic import BaseModel
from typing import List, Optional
import shutil
from pathlib import Path

# Cargar variables del .env
load_dotenv()

app = FastAPI(
    title="API de Vehículos",
    description="API para gestión de vehículos con autenticación",
    version="1.0.0"
)

# Configuración de seguridad
SECRET_KEY = os.getenv("SECRET_KEY", "EnchilasSuzas2004")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# Usar SHA256 para hashing
def get_password_hash(password: str):
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(plain_password: str, hashed_password: str):
    return get_password_hash(plain_password) == hashed_password

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

# Configurar CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Crear directorio para imágenes si no existe
Path("static/images").mkdir(parents=True, exist_ok=True)

# Montar archivos estáticos
app.mount("/static", StaticFiles(directory="static"), name="static")

# Modelos Pydantic
class UserRegister(BaseModel):
    username: str
    email: str
    nombre_completo: str
    password: str

class User(BaseModel):
    id: int
    username: str
    email: str
    nombre_completo: str

class Token(BaseModel):
    access_token: str
    token_type: str

class VehicleCreate(BaseModel):
    marca: str
    modelo: str
    año: int
    color: str
    precio: float
    kilometraje: float
    tipo_combustible: str
    transmision: str
    descripcion: str

class VehicleResponse(BaseModel):
    id: int
    marca: str
    modelo: str
    año: int
    color: str
    precio: float
    kilometraje: float
    tipo_combustible: str
    transmision: str
    descripcion: str
    imagen_url: Optional[str] = None
    disponible: bool
    usuario_id: int

class VehicleImage(BaseModel):
    id: int
    vehiculo_id: int
    imagen_url: str
    es_principal: bool

# Función para conexión a BD
def get_connection_string():
    return "DRIVER={ODBC Driver 17 for SQL Server};SERVER=.;DATABASE=VehiculosDB;UID=sa;PWD=//(AePb)//;TrustServerCertificate=yes"

def get_user(username: str):
    try:
        conn = pyodbc.connect(get_connection_string())
        cursor = conn.cursor()
        cursor.execute("SELECT id, username, email, nombre_completo, password_hash FROM usuarios WHERE username = ? AND activo = 1", username)
        user = cursor.fetchone()
        conn.close()
        
        if user:
            return {
                "id": user[0],
                "username": user[1],
                "email": user[2],
                "nombre_completo": user[3],
                "hashed_password": user[4]
            }
    except Exception as e:
        print(f"Error getting user: {e}")
    return None

def get_user_by_id(user_id: int):
    try:
        conn = pyodbc.connect(get_connection_string())
        cursor = conn.cursor()
        cursor.execute("SELECT id, username, email, nombre_completo FROM usuarios WHERE id = ? AND activo = 1", user_id)
        user = cursor.fetchone()
        conn.close()
        
        if user:
            return {
                "id": user[0],
                "username": user[1],
                "email": user[2],
                "nombre_completo": user[3]
            }
    except Exception as e:
        print(f"Error getting user by id: {e}")
    return None

def authenticate_user(username: str, password: str):
    user = get_user(username)
    if not user:
        return False
    if not verify_password(password, user["hashed_password"]):
        return False
    return user

def create_access_token(data: dict, expires_delta: timedelta = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    user = get_user(username)
    if user is None:
        raise credentials_exception
    return user

# ===== RUTAS DE AUTENTICACIÓN =====
@app.post("/register")
async def register(user_data: UserRegister):
    # Verificar si el usuario ya existe
    if get_user(user_data.username):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered"
        )
    
    try:
        conn = pyodbc.connect(get_connection_string())
        cursor = conn.cursor()
        
        hashed_password = get_password_hash(user_data.password)
        cursor.execute(
            "INSERT INTO usuarios (username, email, nombre_completo, password_hash) VALUES (?, ?, ?, ?)",
            user_data.username, user_data.email, user_data.nombre_completo, hashed_password
        )
        conn.commit()
        conn.close()
        
        return {"message": "User created successfully"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error creating user: {str(e)}"
        )

@app.post("/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    user = authenticate_user(form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user["username"]}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

# ===== CRUD VEHÍCULOS =====
@app.get("/vehicles/", response_model=List[VehicleResponse])
def get_vehicles():
    try:
        conn = pyodbc.connect(get_connection_string())
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT id, marca, modelo, año, color, precio, kilometraje, tipo_combustible, transmision, descripcion, imagen_url, disponible, usuario_id 
            FROM vehiculos 
            WHERE disponible = 1
        """)
        vehicles = []
        for row in cursor:
            vehicles.append({
                "id": row[0],
                "marca": row[1],
                "modelo": row[2],
                "año": row[3],
                "color": row[4],
                "precio": float(row[5]) if row[5] else 0,
                "kilometraje": float(row[6]) if row[6] else 0,
                "tipo_combustible": row[7],
                "transmision": row[8],
                "descripcion": row[9],
                "imagen_url": row[10],
                "disponible": bool(row[11]),
                "usuario_id": row[12]
            })
        
        conn.close()
        return vehicles
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error de base de datos: {str(e)}")

@app.post("/vehicles/")
def create_vehicle(vehicle: VehicleCreate, current_user: User = Depends(get_current_user)):
    try:
        conn = pyodbc.connect(get_connection_string())
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO vehiculos (marca, modelo, año, color, precio, kilometraje, tipo_combustible, transmision, descripcion, usuario_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, 
        vehicle.marca, vehicle.modelo, vehicle.año, 
        vehicle.color, vehicle.precio, vehicle.kilometraje,
        vehicle.tipo_combustible, vehicle.transmision, vehicle.descripcion, current_user["id"])
        
        conn.commit()
        
        cursor.execute("SELECT @@IDENTITY")
        new_id = cursor.fetchone()[0]
        
        conn.close()
        
        return {"message": "Vehículo creado", "id": new_id, **vehicle.dict()}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al crear vehículo: {str(e)}")

@app.get("/vehicles/{vehicle_id}", response_model=VehicleResponse)
def get_vehicle(vehicle_id: int):
    try:
        conn = pyodbc.connect(get_connection_string())
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT id, marca, modelo, año, color, precio, kilometraje, tipo_combustible, transmision, descripcion, imagen_url, disponible, usuario_id 
            FROM vehiculos 
            WHERE id = ? AND disponible = 1
        """, vehicle_id)
        row = cursor.fetchone()
        
        if row:
            vehicle = {
                "id": row[0],
                "marca": row[1],
                "modelo": row[2],
                "año": row[3],
                "color": row[4],
                "precio": float(row[5]) if row[5] else 0,
                "kilometraje": float(row[6]) if row[6] else 0,
                "tipo_combustible": row[7],
                "transmision": row[8],
                "descripcion": row[9],
                "imagen_url": row[10],
                "disponible": bool(row[11]),
                "usuario_id": row[12]
            }
            conn.close()
            return vehicle
        else:
            conn.close()
            raise HTTPException(status_code=404, detail="Vehículo no encontrado")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error de base de datos: {str(e)}")

@app.put("/vehicles/{vehicle_id}")
def update_vehicle(vehicle_id: int, vehicle: VehicleCreate, current_user: User = Depends(get_current_user)):
    try:
        conn = pyodbc.connect(get_connection_string())
        cursor = conn.cursor()
        
        # Verificar que el vehículo existe y pertenece al usuario
        cursor.execute("SELECT id, usuario_id FROM vehiculos WHERE id = ?", vehicle_id)
        existing_vehicle = cursor.fetchone()
        
        if not existing_vehicle:
            conn.close()
            raise HTTPException(status_code=404, detail="Vehículo no encontrado")
        
        if existing_vehicle[1] != current_user["id"]:
            conn.close()
            raise HTTPException(status_code=403, detail="No tienes permisos para editar este vehículo")
        
        cursor.execute("""
            UPDATE vehiculos 
            SET marca = ?, modelo = ?, año = ?, color = ?, precio = ?, kilometraje = ?, 
                tipo_combustible = ?, transmision = ?, descripcion = ?, fecha_actualizacion = GETDATE()
            WHERE id = ?
        """, 
        vehicle.marca, vehicle.modelo, vehicle.año, vehicle.color, vehicle.precio, 
        vehicle.kilometraje, vehicle.tipo_combustible, vehicle.transmision, 
        vehicle.descripcion, vehicle_id)
        
        conn.commit()
        conn.close()
        
        return {"message": "Vehículo actualizado", "id": vehicle_id}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al actualizar vehículo: {str(e)}")

@app.delete("/vehicles/{vehicle_id}")
def delete_vehicle(vehicle_id: int, current_user: User = Depends(get_current_user)):
    try:
        conn = pyodbc.connect(get_connection_string())
        cursor = conn.cursor()
        
        # Verificar que el vehículo existe y pertenece al usuario
        cursor.execute("SELECT id, usuario_id FROM vehiculos WHERE id = ?", vehicle_id)
        existing_vehicle = cursor.fetchone()
        
        if not existing_vehicle:
            conn.close()
            raise HTTPException(status_code=404, detail="Vehículo no encontrado")
        
        if existing_vehicle[1] != current_user["id"]:
            conn.close()
            raise HTTPException(status_code=403, detail="No tienes permisos para eliminar este vehículo")
        
        # Soft delete
        cursor.execute("UPDATE vehiculos SET disponible = 0, fecha_actualizacion = GETDATE() WHERE id = ?", vehicle_id)
        conn.commit()
        conn.close()
        
        return {"message": "Vehículo eliminado"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al eliminar vehículo: {str(e)}")

# ===== MANEJO DE IMÁGENES =====
@app.post("/vehicles/{vehicle_id}/images")
async def upload_vehicle_image(
    vehicle_id: int,
    file: UploadFile = File(...),
    es_principal: bool = Form(False),
    current_user: User = Depends(get_current_user)
):
    try:
        # Verificar que el vehículo existe y pertenece al usuario
        conn = pyodbc.connect(get_connection_string())
        cursor = conn.cursor()
        cursor.execute("SELECT id, usuario_id FROM vehiculos WHERE id = ?", vehicle_id)
        vehicle = cursor.fetchone()
        
        if not vehicle:
            conn.close()
            raise HTTPException(status_code=404, detail="Vehículo no encontrado")
        
        if vehicle[1] != current_user["id"]:
            conn.close()
            raise HTTPException(status_code=403, detail="No tienes permisos para subir imágenes a este vehículo")
        
        # Guardar imagen
        file_extension = file.filename.split('.')[-1]
        filename = f"vehicle_{vehicle_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{file_extension}"
        file_path = f"static/images/{filename}"
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        imagen_url = f"/static/images/{filename}"
        
        # Si es principal, quitar principal de otras imágenes
        if es_principal:
            cursor.execute("UPDATE vehiculo_imagenes SET es_principal = 0 WHERE vehiculo_id = ?", vehicle_id)
        
        # Insertar en la base de datos
        cursor.execute(
            "INSERT INTO vehiculo_imagenes (vehiculo_id, imagen_url, es_principal) VALUES (?, ?, ?)",
            vehicle_id, imagen_url, es_principal
        )
        
        conn.commit()
        conn.close()
        
        return {"message": "Imagen subida correctamente", "imagen_url": imagen_url}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al subir imagen: {str(e)}")

@app.get("/vehicles/{vehicle_id}/images", response_model=List[VehicleImage])
def get_vehicle_images(vehicle_id: int):
    try:
        conn = pyodbc.connect(get_connection_string())
        cursor = conn.cursor()
        
        cursor.execute("SELECT id, vehiculo_id, imagen_url, es_principal FROM vehiculo_imagenes WHERE vehiculo_id = ?", vehicle_id)
        images = []
        for row in cursor:
            images.append({
                "id": row[0],
                "vehiculo_id": row[1],
                "imagen_url": row[2],
                "es_principal": bool(row[3])
            })
        
        conn.close()
        return images
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al obtener imágenes: {str(e)}")

# ===== RUTAS BÁSICAS =====
@app.get("/")
def read_root():
    return {"message": "API de Vehículos funcionando correctamente con SQL Server"}

@app.get("/test-db")
def test_db():
    try:
        conn = pyodbc.connect(get_connection_string())
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM vehiculos WHERE disponible = 1")
        count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM usuarios WHERE activo = 1")
        user_count = cursor.fetchone()[0]
        
        conn.close()
        return {
            "status": "ok", 
            "message": f"Conexión exitosa. Vehículos: {count}, Usuarios: {user_count}"
        }
        
    except Exception as e:
        return {"error": f"Error de conexión: {str(e)}"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)