from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuração lida de variáveis de ambiente (ou do arquivo .env)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://agenda:agenda@localhost:5432/agenda"
    jwt_secret: str = "troque-este-segredo-em-producao-use-32+-bytes"
    jwt_algorithm: str = "HS256"
    jwt_expires_minutes: int = 60

    # Fuso do negócio: horários de funcionamento são cadastrados neste fuso.
    business_timezone: str = "America/Fortaleza"
    # Os agendamentos começam sempre em múltiplos deste valor (ex.: 09:00, 09:15...).
    slot_minutes: int = 15
    # Cliente só pode cancelar com esta antecedência mínima.
    cancel_min_hours: int = 2

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.business_timezone)


@lru_cache
def get_settings() -> Settings:
    return Settings()
