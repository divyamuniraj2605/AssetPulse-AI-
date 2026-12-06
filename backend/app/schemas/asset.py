from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

AssetStatus = Literal["active", "inactive", "under_maintenance", "retired"]


class AssetIn(BaseModel):
    asset_id: str = Field(min_length=2, max_length=30, pattern=r"^[A-Za-z0-9_-]+$")
    asset_name: str = Field(min_length=2, max_length=100)
    machine_type: str = Field(min_length=2, max_length=60)
    manufacturer: Optional[str] = Field(default=None, max_length=80)
    location: Optional[str] = Field(default=None, max_length=100)
    installation_date: Optional[date] = None
    status: AssetStatus = "active"


class AssetUpdate(BaseModel):
    asset_name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    machine_type: Optional[str] = Field(default=None, min_length=2, max_length=60)
    manufacturer: Optional[str] = Field(default=None, max_length=80)
    location: Optional[str] = Field(default=None, max_length=100)
    installation_date: Optional[date] = None
    status: Optional[AssetStatus] = None


class ReadingIn(BaseModel):
    timestamp: Optional[datetime] = None
    temperature: float = Field(ge=-50, le=300)
    vibration: float = Field(ge=0, le=50)
    pressure: float = Field(ge=0, le=1000)
    rotational_speed: float = Field(ge=0, le=20000)
    current: float = Field(ge=0, le=1000)
    operating_hours: float = Field(ge=0, le=1_000_000)
