from pydantic import BaseModel, Field


class Coordinates(BaseModel):
    lat: float = Field(ge=-24.0, le=-23.3)
    lon: float = Field(ge=-46.9, le=-46.3)


class GeocodeResult(BaseModel):
    coordinates: Coordinates
    formatted_address: str
    partial_match: bool


class Poi(BaseModel):
    pillar: str
    place_id: str
    name: str
    type: str
    lat: float
    lon: float
    straight_m: float
    drive_m: int
    drive_s: int
    rating: float | None = None
    user_rating_count: int | None = None
    price_level: str | None = None
