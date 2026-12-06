from typing import Literal, Optional

from pydantic import BaseModel, Field


class ChatIn(BaseModel):
    message: str = Field(min_length=2, max_length=500)


class ReportIn(BaseModel):
    report_type: Literal["monthly_maintenance", "asset_health", "downtime_cost"] = "monthly_maintenance"
    month: Optional[str] = Field(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="YYYY-MM")
