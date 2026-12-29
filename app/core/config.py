from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    # FastAPI Settings
    API_PREFIX: str = "/api"
    APP_VERSION: str = "1.0.0"

    # Model Training Settings
    MAX_TRAINING_EPOCHS: int = 30
    EARLY_STOPPING_PATIENCE: int = 5
    MIN_TRAINING_SAMPLES: int = 5

    # OpenAI / Third-Party API Keys (add more as needed)
    # OPENAI_API_KEY: str
    GOOGLE_API_KEY: str

    # Other Settings
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    JWT_MINUTES_TO_EXPIRE: int = 60 * 24  # 1 day
    JWT_REFRESH_DAYS_TO_EXPIRE: int = 7

    # OAuth2 Settings
    FRONTEND_URL: str = "http://localhost:5173"
    GOOGLE_CLIENT_ID: str | None = None
    GOOGLE_CLIENT_SECRET: str | None = None
    GOOGLE_REDIRECT_URI: str | None = None
    GITHUB_CLIENT_ID: str | None = None
    GITHUB_CLIENT_SECRET: str | None = None
    GITHUB_REDIRECT_URI: str | None = None

    # Vector Database Configuration
    # VECTOR_DB_TYPE: str = "chroma"
    # VECTOR_DB_HOST: str = "localhost"
    # VECTOR_DB_PORT: int = 8000
    # VECTOR_DB_COLLECTION_NAME: str = "user_embeddings"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()