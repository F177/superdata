from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    mongo_url: str = "mongodb://root:superdatapass@localhost:27017"
    mongo_db: str = "superdata"

    postgres_url: str = "postgresql://postgres:superdatapass@localhost:5432/superdata"

    qdrant_host: str = "localhost"
    qdrant_port: int = 6333

    neo4j_url: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "superdatapass"

    redis_url: str = "redis://localhost:6379/0"


settings = Settings()
