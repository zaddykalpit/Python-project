from pydantic import BaseModel, Field

class RiskCalculationRequest(BaseModel):
    flood_weight: float = Field(0.333, description="Weight for flood hazard (0.0 to 1.0)", ge=0.0, le=1.0)
    landslide_weight: float = Field(0.333, description="Weight for landslide hazard (0.0 to 1.0)", ge=0.0, le=1.0)
    earthquake_weight: float = Field(0.334, description="Weight for earthquake hazard (0.0 to 1.0)", ge=0.0, le=1.0)
