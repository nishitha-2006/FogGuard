from datetime import datetime, timezone
from enum import StrEnum
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field, field_validator

from .schemas import InputModel


class StationCode(StrEnum):
    DEN = "DEN"
    BJC = "BJC"
    APA = "APA"
    EGE = "EGE"
    ASE = "ASE"


class Station(BaseModel):
    code: StationCode
    name: str
    latitude: float
    longitude: float


STATIONS = {
    StationCode.DEN: Station(code="DEN", name="Denver International", latitude=39.8617, longitude=-104.6732),
    StationCode.BJC: Station(code="BJC", name="Rocky Mountain Metropolitan", latitude=39.9088, longitude=-105.1172),
    StationCode.APA: Station(code="APA", name="Centennial", latitude=39.5701, longitude=-104.8493),
    StationCode.EGE: Station(code="EGE", name="Eagle County Regional", latitude=39.6426, longitude=-106.9177),
    StationCode.ASE: Station(code="ASE", name="Aspen–Pitkin County", latitude=39.2232, longitude=-106.8688),
}


class ForecastHour(BaseModel):
    valid_at: AwareDatetime
    temperature_c: float | None
    relative_humidity_pct: float | None
    dew_point_c: float | None
    wind_speed_kmh: float | None
    precipitation_mm: float | None
    visibility_m: float | None


class ForecastResponse(BaseModel):
    source: Literal["open_meteo"] = "open_meteo"
    data_kind: Literal["forecast"] = "forecast"
    station: Station
    retrieved_at: AwareDatetime
    hours: list[ForecastHour]


class FogRequest(InputModel):
    station: StationCode
    valid_at: AwareDatetime

    @field_validator("valid_at")
    @classmethod
    def validate_hour(cls, value: datetime) -> datetime:
        utc = value.astimezone(timezone.utc)
        if utc.minute or utc.second or utc.microsecond:
            raise ValueError("Select a whole forecast hour.")
        return utc


class Importance(BaseModel):
    feature: str
    label: str
    tree_importance: float
    mean_abs_shap: float


class Metrics(BaseModel):
    precision: float
    recall: float
    f1: float
    roc_auc: float
    average_precision: float
    brier_score: float
    confusion_matrix: tuple[tuple[int, int], tuple[int, int]]
    rows: int
    fog_events: int


class Candidate(BaseModel):
    name: str
    threshold: float
    validation: Metrics
    test: Metrics


class Split(BaseModel):
    start: str
    end_exclusive: str
    rows: int
    fog_events: int


class ModelInfo(BaseModel):
    version: str
    algorithm: str
    trained_at: AwareDatetime
    source: str
    stations: list[StationCode]
    target: str
    threshold: float = Field(ge=0, le=1)
    feature_importance: list[Importance]
    score_space: Literal["tree probability", "raw log-odds"]
    candidates: dict[str, Candidate]
    splits: dict[str, Split]
    dataset_sha256: str


class Contribution(BaseModel):
    feature: str
    label: str
    value: float
    unit: str
    shap_value: float


class Explanation(BaseModel):
    score_space: Literal["tree probability", "raw log-odds"]
    base_score: float
    raw_score: float
    contributions: list[Contribution]


class FogPrediction(BaseModel):
    source: Literal["open_meteo"] = "open_meteo"
    data_kind: Literal["forecast_prediction"] = "forecast_prediction"
    station: Station
    forecast_retrieved_at: AwareDatetime
    forecast: ForecastHour
    model_version: str
    fog_probability: float = Field(ge=0, le=1, allow_inf_nan=False)
    visibility_category: Literal["fog_limited_le_1km", "fog_limited_not_indicated"]
    risk_category: Literal["low", "elevated", "high"]
    explanation: Explanation


class ServiceIssue(BaseModel):
    code: str
    message: str
    missing_fields: list[str] = Field(default_factory=list)


class ServiceErrorResponse(BaseModel):
    detail: ServiceIssue
