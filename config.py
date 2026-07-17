"""
Configuration management for WhatsApp Bot v2026
Loads settings from environment variables with validation
"""

from pydantic_settings import BaseSettings
from pydantic import Field, field_validator
from typing import Optional
from datetime import time
import os


class Settings(BaseSettings):
    """Application settings with validation"""
    
    # Meta WhatsApp Cloud API
    meta_app_id: str = Field(..., env="META_APP_ID")
    meta_app_secret: str = Field(..., env="META_APP_SECRET")
    meta_access_token: str = Field(..., env="META_ACCESS_TOKEN")
    meta_verify_token: str = Field(..., env="META_VERIFY_TOKEN")
    meta_phone_number_id: str = Field(..., env="META_PHONE_NUMBER_ID")
    meta_business_account_id: str = Field(..., env="META_BUSINESS_ACCOUNT_ID")
    
    # Database
    database_url: str = Field(..., env="DATABASE_URL")
    
    # Redis
    redis_url: str = Field(default="redis://localhost:6379/0", env="REDIS_URL")
    
    # Server
    host: str = Field(default="0.0.0.0", env="HOST")
    port: int = Field(default=8000, env="PORT")
    webhook_path: str = Field(default="/webhook/whatsapp", env="WEBHOOK_PATH")
    
    # Business Hours
    business_hours_start: str = Field(default="09:00", env="BUSINESS_HOURS_START")
    business_hours_end: str = Field(default="17:00", env="BUSINESS_HOURS_END")
    business_timezone: str = Field(default="Asia/Jakarta", env="BUSINESS_TIMEZONE")
    
    # Compliance
    consent_version: str = Field(default="v1", env="CONSENT_VERSION")
    data_retention_days: int = Field(default=30, env="DATA_RETENTION_DAYS")
    privacy_policy_url: str = Field(..., env="PRIVACY_POLICY_URL")
    
    # Rate Limiting
    rate_limit_messages_per_hour: int = Field(default=20, env="RATE_LIMIT_MESSAGES_PER_HOUR")
    rate_limit_cooldown_seconds: int = Field(default=300, env="RATE_LIMIT_COOLDOWN_SECONDS")
    
    # Frustration Detection
    frustration_threshold: int = Field(default=3, env="FRUSTRATION_THRESHOLD")
    handover_email: str = Field(default="support@company.com", env="HANDOVER_EMAIL")
    
    # Logging
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    log_format: str = Field(default="json", env="LOG_FORMAT")
    
    # Security
    secret_key: str = Field(..., env="SECRET_KEY")
    encryption_key: str = Field(..., env="ENCRYPTION_KEY")
    
    @field_validator("encryption_key")
    @classmethod
    def validate_encryption_key(cls, v):
        if len(v) < 32:
            raise ValueError("Encryption key must be at least 32 characters")
        return v
    
    @field_validator("data_retention_days")
    @classmethod
    def validate_retention_days(cls, v):
        if v < 1 or v > 365:
            raise ValueError("Data retention days must be between 1 and 365")
        return v
    
    @field_validator("rate_limit_messages_per_hour")
    @classmethod
    def validate_rate_limit(cls, v):
        if v < 1 or v > 100:
            raise ValueError("Rate limit must be between 1 and 100 messages per hour")
        return v
    
    class Config:
        env_file = ".env"
        case_sensitive = False


# Global settings instance
settings = Settings()
