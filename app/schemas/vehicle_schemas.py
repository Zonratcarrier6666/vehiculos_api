from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class VehicleBase(BaseModel):
    marca: str
    modelo: str
    año: int
    color: Optional[str] = None
    precio: Optional[float] = None
    kilometraje: Optional[float] = None
    tipo_combustible: Optional[str] = None
    transmision: Optional[str] = None
    descripcion: Optional[str] = None

class VehicleCreate(VehicleBase):
    pass

class VehicleUpdate(BaseModel):
    marca: Optional[str] = None
    modelo: Optional[str] = None
    año: Optional[int] = None
    color: Optional[str] = None
    precio: Optional[float] = None
    kilometraje: Optional[float] = None
    tipo_combustible: Optional[str] = None
    transmision: Optional[str] = None
    descripcion: Optional[str] = None
    disponible: Optional[bool] = None

class VehicleResponse(VehicleBase):
    id: int
    imagen_url: Optional[str]
    disponible: bool
    usuario_id: Optional[int]
    fecha_creacion: datetime
    fecha_actualizacion: datetime

    class Config:
        from_attributes = True