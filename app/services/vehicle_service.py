from sqlalchemy.orm import Session
from app.models.vehicle_models import Vehicle
from app.schemas.vehicle_schemas import VehicleCreate, VehicleUpdate
from typing import List
from fastapi import HTTPException, status

def get_vehicles(db: Session, skip: int = 0, limit: int = 100):
    return db.query(Vehicle).filter(Vehicle.disponible == True).offset(skip).limit(limit).all()

def get_vehicle_by_id(db: Session, vehicle_id: int):
    vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if not vehicle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehículo no encontrado"
        )
    return vehicle

def create_vehicle(db: Session, vehicle: VehicleCreate, user_id: int):
    db_vehicle = Vehicle(**vehicle.dict(), usuario_id=user_id)
    db.add(db_vehicle)
    db.commit()
    db.refresh(db_vehicle)
    return db_vehicle

def update_vehicle(db: Session, vehicle_id: int, vehicle: VehicleUpdate):
    db_vehicle = get_vehicle_by_id(db, vehicle_id)
    
    update_data = vehicle.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_vehicle, field, value)
    
    db.commit()
    db.refresh(db_vehicle)
    return db_vehicle

def delete_vehicle(db: Session, vehicle_id: int):
    db_vehicle = get_vehicle_by_id(db, vehicle_id)
    db_vehicle.disponible = False
    db.commit()
    return {"message": "Vehículo eliminado correctamente"}