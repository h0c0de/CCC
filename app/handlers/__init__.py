"""Handlers package initialization"""

from app.handlers.consent import ConsentHandler
from app.handlers.service import ServiceHandler
from app.handlers.handover import HandoverHandler

__all__ = ["ConsentHandler", "ServiceHandler", "HandoverHandler"]
