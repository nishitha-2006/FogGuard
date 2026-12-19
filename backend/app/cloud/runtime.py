from dataclasses import dataclass

import boto3
import httpx
from botocore.config import Config

from ..config import Settings
from ..services.prediction import PredictionService
from ..services.route_analysis import RouteAnalysisService
from ..services.route_forecast import RouteForecastService
from ..services.routing import RoutingService
from ..services.warnings import WarningService
from ..services.weather import ForecastService
from .artifacts import S3ModelArtifact
from .auth import CognitoAuth
from .notifications import SnsNotifications
from .storage import MonitorStore

AWS_CONFIG = Config(connect_timeout=4, read_timeout=8, retries={"total_max_attempts": 2, "mode": "standard"})


@dataclass
class Runtime:
    weather: ForecastService
    routing: RoutingService
    warnings: WarningService
    prediction: PredictionService
    route_analysis: RouteAnalysisService


@dataclass
class Cloud:
    session: boto3.Session | None
    auth: CognitoAuth | None
    store: MonitorStore | None
    notifier: SnsNotifications | None


def build_cloud(settings: Settings) -> Cloud:
    uses_aws = settings.monitor_table or settings.bedrock_model_id or settings.model_bucket
    session = boto3.Session(region_name=settings.aws_region) if uses_aws else None
    auth = (
        CognitoAuth(str(settings.cognito_issuer), settings.cognito_client_id)
        if settings.cognito_issuer and settings.cognito_client_id else None
    )
    store = MonitorStore(session.client("dynamodb", config=AWS_CONFIG), settings.monitor_table) if settings.monitor_table else None
    notifier = (
        SnsNotifications(session.client("sns", config=AWS_CONFIG), settings.sns_topic_prefix)
        if session and settings.sns_topic_prefix else None
    )
    return Cloud(session, auth, store, notifier)


def build_prediction(settings: Settings, cloud: Cloud) -> PredictionService:
    artifact = None
    if settings.model_bucket:
        artifact = S3ModelArtifact(
            cloud.session.client("s3", config=AWS_CONFIG), settings.model_bucket,
            settings.model_key, settings.model_sha256, settings.model_version_id,
        )
    return PredictionService(settings.model_path, artifact.resolve if artifact else None)


def build_runtime(settings: Settings, client: httpx.AsyncClient, prediction: PredictionService) -> Runtime:
    weather = ForecastService(client, str(settings.open_meteo_url), settings.weather_cache_seconds)
    routing = RoutingService(client, str(settings.osrm_url))
    warnings = WarningService(client, str(settings.nws_alerts_url), settings.nws_user_agent)
    analysis = RouteAnalysisService(
        routing, RouteForecastService(client, str(settings.open_meteo_url), settings.weather_cache_seconds),
        warnings, prediction,
    )
    return Runtime(weather, routing, warnings, prediction, analysis)
