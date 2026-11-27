from pydantic import BaseModel, Field, model_validator

from src.collectors.lotes import Lote
from src.collectors.zoneamento import Zoneamento
from src.ml.comparaveis import Estimativa, Transacao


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


class ConsultaResponse(BaseModel):
    coordenadas: Coordinates
    lote: Lote | None
    zoneamento: Zoneamento
    avisos: list[str]


class ConfigFront(BaseModel):
    google_maps_api_key: str | None


class AnaliseRequest(BaseModel):
    endereco: str | None = Field(default=None, min_length=3, max_length=300)
    coordenadas: Coordinates | None = None

    @model_validator(mode="after")
    def _endereco_ou_coordenadas(self) -> "AnaliseRequest":
        # com coordenadas, o endereço é só o rótulo (vem da sugestão escolhida)
        if self.endereco is None and self.coordenadas is None:
            raise ValueError("informe o endereço ou as coordenadas")
        return self


class Equipamento(BaseModel):
    nome: str
    lat: float
    lon: float
    distancia_m: int


class CategoriaEntorno(BaseModel):
    id: str
    nome: str
    equipamentos: list[Equipamento]


class AnaliseResponse(BaseModel):
    endereco: str | None
    coordenadas: Coordinates
    lote: Lote | None
    zoneamento: Zoneamento
    estimativa: Estimativa | None
    transacoes: list[Transacao]
    entorno: list[CategoriaEntorno]
    raio_entorno_m: int
    avisos: list[str]
