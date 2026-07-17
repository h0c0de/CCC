"""
Logging utilities for WhatsApp Bot v2026
Structured logging with compliance audit trail
"""

import structlog
import logging
from config import settings


def setup_logging():
    """Configure structured logging"""
    
    # Configure logging level
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)
    
    # Configure handlers
    handlers = []
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    handlers.append(console_handler)
    
    # Configure root logger
    logging.basicConfig(
        format="%(message)s",
        level=log_level,
        handlers=handlers
    )
    
    # Configure structlog
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer() if settings.log_format == "json" else structlog.dev.ConsoleRenderer()
        ],
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
    
    return structlog.get_logger()


# Global logger instance
logger = setup_logging()


def log_consent_action(user_id: int, action: str, details: dict = None):
    """Log consent-related actions for UU PDP compliance"""
    logger.info(
        "consent_action",
        user_id=user_id,
        action=action,
        details=details or {},
        compliance_category="UU_PDP"
    )


def log_message_sent(conversation_id: int, message_type: str, template_name: str = None):
    """Log outbound messages for audit trail"""
    logger.info(
        "message_sent",
        conversation_id=conversation_id,
        message_type=message_type,
        template_name=template_name,
        compliance_category="META_AUDIT"
    )


def log_message_received(conversation_id: int, content_preview: str):
    """Log inbound messages for audit trail"""
    logger.info(
        "message_received",
        conversation_id=conversation_id,
        content_preview=content_preview[:100] if content_preview else None,
        compliance_category="META_AUDIT"
    )


def log_rate_limit_triggered(user_id: int, count: int):
    """Log rate limiting events"""
    logger.warning(
        "rate_limit_triggered",
        user_id=user_id,
        messages_count=count,
        compliance_category="ANTI_SPAM"
    )


def log_frustration_detected(user_id: int, score: float, reason: str):
    """Log frustration detection events"""
    logger.warning(
        "frustration_detected",
        user_id=user_id,
        frustration_score=score,
        reason=reason,
        compliance_category="QUALITY"
    )


def log_handover_escalated(user_id: int, reason: str, escalated_to: str = None):
    """Log handover to human agent"""
    logger.info(
        "handover_escalated",
        user_id=user_id,
        reason=reason,
        escalated_to=escalated_to,
        compliance_category="QUALITY"
    )


def log_data_deletion(user_id: int, data_type: str, record_count: int):
    """Log data deletion for 30-day retention compliance"""
    logger.info(
        "data_deletion",
        user_id=user_id,
        data_type=data_type,
        record_count=record_count,
        compliance_category="UU_PDP_RETENTION"
    )
