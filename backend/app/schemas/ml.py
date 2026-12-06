from pydantic import BaseModel, Field


class PredictIn(BaseModel):
    temperature: float = Field(ge=-50, le=300, description="Temperature in °C")
    vibration: float = Field(ge=0, le=50, description="Vibration velocity, mm/s")
    pressure: float = Field(ge=0, le=1000, description="Operating pressure (psi/bar scale of the dataset)")
    rotational_speed: float = Field(ge=0, le=20000, description="RPM")
    current: float = Field(ge=0, le=1000, description="Motor current, A")
    operating_hours: float = Field(ge=0, le=1_000_000, description="Operating hours since last overhaul")
