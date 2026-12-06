from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field

Priority = Literal["low", "medium", "high", "critical"]
TaskStatus = Literal["open", "in_progress", "completed", "cancelled"]


class MaintenanceIn(BaseModel):
    asset_id: str = Field(min_length=2, max_length=30)
    issue: str = Field(min_length=3, max_length=500)
    fault_category: Optional[str] = Field(default=None, max_length=50)
    priority: Priority = "medium"
    assigned_technician: Optional[str] = None
    scheduled_date: date


class MaintenanceUpdate(BaseModel):
    issue: Optional[str] = Field(default=None, min_length=3, max_length=500)
    fault_category: Optional[str] = Field(default=None, max_length=50)
    priority: Optional[Priority] = None
    status: Optional[TaskStatus] = None
    assigned_technician: Optional[str] = None
    scheduled_date: Optional[date] = None
    completion_date: Optional[date] = None
    action_taken: Optional[str] = Field(default=None, max_length=1000)
    cost: Optional[float] = Field(default=None, ge=0, le=100_000_000)
    downtime_hours: Optional[float] = Field(default=None, ge=0, le=100_000)
