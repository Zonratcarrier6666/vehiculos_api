from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
from dotenv import load_dotenv

# Cargar .env explícitamente
load_dotenv()

# DEBUG: Ver qué se está cargando
print("=== DEBUG DATABASE ===")
print(f"Directorio actual: {os.getcwd()}")
print(f"Archivo .env existe: {os.path.exists('.env')}")
print(f"DATABASE_URL: {os.getenv('DATABASE_URL')}")
print("======================")

# Tu conexión real de SQL Server
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    print("❌ DATABASE_URL no encontrado en .env")
    # Usar SQLite como fallback
    DATABASE_URL = "sqlite:///./vehiculos.db"
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
    print("🔄 Usando SQLite temporalmente")
else:
    print(f"🔗 Conectando a SQL Server...")
    try:
        engine = create_engine(DATABASE_URL)
        # Probar la conexión
        with engine.connect() as conn:
            print("✅ Conexión a SQL Server exitosa!")
    except Exception as e:
        print(f"❌ Error de conexión: {e}")
        # Usar SQLite como fallback
        DATABASE_URL = "sqlite:///./vehiculos.db"
        engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
        print("🔄 Usando SQLite temporalmente")

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()