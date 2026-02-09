"""
Application configuration management - Hunyuan-MT-7B only.

This module handles all configuration settings using environment variables
and pydantic-settings for validation.
"""

import os
from typing import List, Union
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.

    All settings can be overridden via environment variables or .env file.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    # Application
    app_env: str = Field(default="development", description="Application environment")
    debug: bool = Field(default=True, description="Debug mode")
    secret_key: str = Field(default="dev-secret-key-change-in-production", description="Secret key for sessions")
    app_name: str = Field(default="Hunyuan Translation System", description="Application name")

    # API Configuration
    api_v1_prefix: str = Field(default="/api/v1", description="API version 1 prefix")
    api_rate_limit: int = Field(default=100, description="API rate limit per minute")

    # Hunyuan Translation (Tencent's WMT25-winning model via API)
    hunyuan_model: str = Field(default="tencent/Hunyuan-MT-7B", description="Hunyuan model identifier")
    hunyuan_token: str = Field(default="", description="HuggingFace API token for Hunyuan")
    hunyuan_endpoint_url: str = Field(default="", description="HuggingFace Inference Endpoint URL")
    hunyuan_max_tokens: int = Field(default=2048, description="Maximum tokens to generate")
    hunyuan_temperature: float = Field(default=0.7, description="Temperature for translation (official recommendation: 0.7)")
    hunyuan_top_p: float = Field(default=0.6, description="Top-p sampling parameter (official recommendation: 0.6)")
    hunyuan_top_k: int = Field(default=20, description="Top-k sampling parameter (official recommendation: 20)")
    hunyuan_repetition_penalty: float = Field(default=1.05, description="Repetition penalty (official recommendation: 1.05)")
    hunyuan_presence_penalty: float = Field(default=0.0, description="Presence penalty")
    hunyuan_frequency_penalty: float = Field(default=0.0, description="Frequency penalty")

    # Database
    database_url: str = Field(
        default="sqlite:///./app.db",
        description="Database connection string"
    )

    # Redis
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection string"
    )

    # Celery
    celery_broker_url: str = Field(
        default="redis://localhost:6379/0",
        description="Celery broker URL"
    )
    celery_result_backend: str = Field(
        default="redis://localhost:6379/0",
        description="Celery result backend URL"
    )
    celery_task_time_limit: int = Field(
        default=3600,
        description="Task time limit in seconds (1 hour)"
    )
    celery_task_soft_time_limit: int = Field(
        default=3300,
        description="Task soft time limit in seconds (55 minutes)"
    )
    celery_worker_concurrency: int = Field(
        default=4,
        description="Number of concurrent worker processes"
    )
    celery_task_max_retries: int = Field(
        default=3,
        description="Maximum number of task retries"
    )
    celery_task_retry_backoff: int = Field(
        default=10,
        description="Exponential backoff in seconds"
    )

    # File Storage
    storage_path: str = Field(
        default="./user-generated-data",
        description="Base path for file storage"
    )
    upload_path: str = Field(
        default="./user-generated-data/uploads",
        description="Upload directory path"
    )
    processed_path: str = Field(
        default="./user-generated-data/processed",
        description="Processed files directory path"
    )
    temp_path: str = Field(
        default="./user-generated-data/temp",
        description="Temporary files directory path"
    )
    upload_max_size: int = Field(
        default=104857600,
        description="Max upload size in bytes (100MB)"
    )
    file_expiry_hours: int = Field(
        default=24,
        description="File expiry time in hours"
    )

    # Translation Configuration
    translation_batch_size: int = Field(
        default=5,
        description="Number of concurrent translation requests"
    )
    chunk_size: int = Field(
        default=1500,
        description="Translation chunk size in tokens"
    )
    chunk_overlap: int = Field(
        default=100,
        description="Overlap between chunks in tokens"
    )

    # WebSocket
    ws_cors_origins: Union[str, List[str]] = Field(
        default="http://localhost:3000,http://localhost:3000",
        description="CORS origins for WebSocket (comma-separated string or list)"
    )

    # CORS
    cors_origins: Union[str, List[str]] = Field(
        default="http://localhost:3000,http://localhost:3000,http://127.0.0.1:3000",
        description="Allowed CORS origins (comma-separated string or list)"
    )
    cors_allow_credentials: bool = Field(
        default=True,
        description="Allow credentials in CORS"
    )
    cors_allow_methods: Union[str, List[str]] = Field(
        default="*",
        description="Allowed HTTP methods (comma-separated string or list)"
    )
    cors_allow_headers: Union[str, List[str]] = Field(
        default="*",
        description="Allowed HTTP headers (comma-separated string or list)"
    )

    @field_validator('ws_cors_origins', 'cors_origins', 'cors_allow_methods', 'cors_allow_headers', mode='before')
    @classmethod
    def parse_cors_list(cls, v):
        """Parse comma-separated string or list for CORS settings."""
        if isinstance(v, str):
            # Split by comma and strip whitespace
            return [item.strip() for item in v.split(',') if item.strip()]
        return v

    # Logging
    log_level: str = Field(
        default="INFO",
        description="Logging level"
    )

    # Property aliases for backward compatibility
    @property
    def upload_dir(self) -> str:
        """Alias for upload_path."""
        return self.upload_path

    @property
    def processed_dir(self) -> str:
        """Alias for processed_path."""
        return self.processed_path

    @property
    def temp_dir(self) -> str:
        """Alias for temp_path."""
        return self.temp_path

    def get_upload_path(self, job_id: str) -> str:
        """Get upload path for a specific job."""
        return os.path.join(self.upload_path, job_id)

    def get_processed_path(self, job_id: str) -> str:
        """Get processed path for a specific job."""
        return os.path.join(self.processed_path, job_id)

    def get_temp_path(self, job_id: str) -> str:
        """Get temp path for a specific job."""
        return os.path.join(self.temp_path, job_id)

    def ensure_directories(self) -> None:
        """Ensure all required directories exist."""
        directories = [
            self.storage_path,
            self.upload_path,
            self.processed_path,
            self.temp_path,
        ]
        for directory in directories:
            os.makedirs(directory, exist_ok=True)


# Global settings instance
settings = Settings()

# Ensure directories exist on import
settings.ensure_directories()
