from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    DEBUG: bool
    LOG_LEVEL: str

    # FastAPI Settings
    API_PREFIX: str
    APP_VERSION: str

    # Model Training Settings
    MAX_TRAINING_EPOCHS: int
    EARLY_STOPPING_PATIENCE: int
    MIN_TRAINING_SAMPLES: int

    # OpenAI / Third-Party API Keys (add more as needed)
    # OPENAI_API_KEY: str
    GOOGLE_API_KEY: str

    # Other Settings
    JWT_SECRET: str
    JWT_ALGORITHM: str
    JWT_MINUTES_TO_EXPIRE: int
    JWT_REFRESH_DAYS_TO_EXPIRE: int

    # OAuth2 Settings
    FRONTEND_URL: str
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

    # Object Storage Configuration
    SUPABASE_API_KEY: str
    SUPABASE_API_URL: str
    SUPABASE_STORAGE_BUCKET: str

    # Local Embedding Model (768-dim)
    EMBEDDING_MODEL_NAME: str
    

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()