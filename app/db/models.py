"""
Database models for WhatsApp Bot v2026
PostgreSQL schema for persistent data storage
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, JSON, Float
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime, timedelta
from config import settings

Base = declarative_base()


class User(Base):
    """User table - stores minimal user info"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    whatsapp_id = Column(String(50), unique=True, nullable=False, index=True)
    phone_number = Column(String(20), nullable=False)
    name = Column(String(100))
    
    # Consent tracking (UU PDP compliance)
    consent_granted = Column(Boolean, default=False)
    consent_timestamp = Column(DateTime)
    consent_version = Column(String(20))
    consent_ip = Column(String(45))  # IPv6 compatible
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_active_at = Column(DateTime)
    
    # Data expiration (30-day retention)
    expires_at = Column(DateTime, default=lambda: datetime.utcnow() + timedelta(days=settings.data_retention_days))
    
    def is_consent_valid(self) -> bool:
        """Check if consent is still valid"""
        if not self.consent_granted or not self.consent_timestamp:
            return False
        
        # Check if consent has expired (30 days)
        expiry = self.consent_timestamp + timedelta(days=settings.data_retention_days)
        return datetime.utcnow() < expiry
    
    def to_dict(self) -> dict:
        """Convert to dictionary (anonymized for analytics)"""
        return {
            "whatsapp_id": self.whatsapp_id,
            "consent_granted": self.consent_granted,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_active_at": self.last_active_at.isoformat() if self.last_active_at else None,
        }


class Conversation(Base):
    """Conversation table - stores conversation history"""
    __tablename__ = "conversations"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(100), unique=True, nullable=False, index=True)
    user_id = Column(Integer, nullable=False)  # Foreign key to users.id
    
    # Message tracking
    message_count = Column(Integer, default=0)
    last_message_at = Column(DateTime)
    
    # State tracking
    current_state = Column(String(50), default="CONSENT_PENDING")
    collected_data = Column(JSON, default=dict)
    
    # Frustration tracking
    frustration_score = Column(Float, default=0.0)
    language_detected = Column(String(10), default="id")
    
    # Handover tracking
    handover_attempted = Column(Boolean, default=False)
    handover_escalated_to = Column(String(100))
    handover_reason = Column(Text)
    
    # Compliance
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, default=lambda: datetime.utcnow() + timedelta(days=settings.data_retention_days))
    
    def is_within_24h_window(self) -> bool:
        """Check if conversation is within 24-hour window"""
        if not self.last_message_at:
            return False
        
        from datetime import timedelta
        return datetime.utcnow() - self.last_message_at < timedelta(hours=24)
    
    def can_send_freeform(self) -> bool:
        """Check if free-form messages are allowed (within 24h window)"""
        return self.is_within_24h_window()


class MessageLog(Base):
    """Message log table - audit trail for compliance"""
    __tablename__ = "message_logs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    conversation_id = Column(Integer, nullable=False, index=True)
    
    # Message details
    direction = Column(String(10), nullable=False)  # 'inbound' or 'outbound'
    message_type = Column(String(20))  # 'text', 'template', 'button', etc.
    content = Column(Text)
    template_name = Column(String(100))
    
    # Timestamps
    sent_at = Column(DateTime, default=datetime.utcnow)
    
    # Metadata (renamed from 'metadata' which is reserved)
    msg_metadata = Column(JSON, default=dict)
    
    # Retention (keep for 5 years for audit)
    expires_at = Column(DateTime, default=lambda: datetime.utcnow() + timedelta(days=5*365))


class ConsentLog(Base):
    """Consent log table - immutable audit trail for UU PDP compliance"""
    __tablename__ = "consent_logs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    
    # Consent action
    action = Column(String(20), nullable=False)  # 'granted', 'refused', 'withdrawn'
    consent_version = Column(String(20), nullable=False)
    
    # Context
    ip_address = Column(String(45))
    user_agent = Column(String(255))
    
    # Timestamp (immutable)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Retention (5 years minimum per UU PDP)
    expires_at = Column(DateTime, default=lambda: datetime.utcnow() + timedelta(days=5*365))


class RateLimitLog(Base):
    """Rate limit log table - track message frequency"""
    __tablename__ = "rate_limit_logs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    
    # Timestamp
    sent_at = Column(DateTime, default=datetime.utcnow, index=True)
    
    # Auto-cleanup after 24 hours
    expires_at = Column(DateTime, default=lambda: datetime.utcnow() + timedelta(hours=24))
