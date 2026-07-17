"""
State Manager for WhatsApp Bot v2026
Redis-based session state management
"""

import json
import redis.asyncio as redis
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
from config import settings


class StateManager:
    """Manage conversation state in Redis"""
    
    def __init__(self):
        self.redis = redis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True
        )
        self.session_ttl = timedelta(days=settings.data_retention_days)
    
    async def get_session(self, whatsapp_id: str) -> Optional[Dict[str, Any]]:
        """Get session state for a user"""
        key = f"session:{whatsapp_id}"
        data = await self.redis.get(key)
        
        if not data:
            return None
        
        return json.loads(data)
    
    async def set_session(self, whatsapp_id: str, state: Dict[str, Any]) -> None:
        """Set session state for a user"""
        key = f"session:{whatsapp_id}"
        
        # Add metadata
        state["updated_at"] = datetime.utcnow().isoformat()
        state["compliance_version"] = "2026.1"
        
        await self.redis.setex(
            key,
            int(self.session_ttl.total_seconds()),
            json.dumps(state)
        )
    
    async def update_session_field(
        self, 
        whatsapp_id: str, 
        field: str, 
        value: Any
    ) -> None:
        """Update a specific field in session state"""
        session = await self.get_session(whatsapp_id)
        
        if session:
            session[field] = value
            await self.set_session(whatsapp_id, session)
    
    async def increment_frustration(
        self, 
        whatsapp_id: str, 
        increment: float = 1.0
    ) -> float:
        """Increment frustration score and return new value"""
        session = await self.get_session(whatsapp_id)
        
        if not session:
            session = self._create_default_session(whatsapp_id)
        
        current_score = session.get("state", {}).get("frustration_score", 0.0)
        new_score = current_score + increment
        
        if "state" not in session:
            session["state"] = {}
        session["state"]["frustration_score"] = new_score
        
        await self.set_session(whatsapp_id, session)
        
        return new_score
    
    async def reset_frustration(self, whatsapp_id: str) -> None:
        """Reset frustration score"""
        session = await self.get_session(whatsapp_id)
        
        if session and "state" in session:
            session["state"]["frustration_score"] = 0.0
            await self.set_session(whatsapp_id, session)
    
    async def record_message_count(self, whatsapp_id: str) -> int:
        """Record message count and return new count"""
        session = await self.get_session(whatsapp_id)
        
        if not session:
            session = self._create_default_session(whatsapp_id)
        
        if "state" not in session:
            session["state"] = {}
        
        current_count = session["state"].get("message_count", 0)
        new_count = current_count + 1
        session["state"]["message_count"] = new_count
        
        await self.set_session(whatsapp_id, session)
        
        return new_count
    
    async def detect_language(self, whatsapp_id: str, text: str) -> str:
        """Detect and store language from message"""
        # Simple heuristic detection
        # In production, use proper language detection library
        
        id_indicators = ["saya", "anda", "tidak", "yang", "dan", "atau", "dengan"]
        en_indicators = ["i", "you", "the", "and", "or", "with", "is", "are"]
        
        text_lower = text.lower()
        id_count = sum(1 for word in id_indicators if word in text_lower)
        en_count = sum(1 for word in en_indicators if word in text_lower)
        
        detected = "id" if id_count >= en_count else "en"
        
        await self.update_session_field(whatsapp_id, "language_detected", detected)
        
        return detected
    
    async def delete_session(self, whatsapp_id: str) -> bool:
        """Delete session (on consent withdrawal or expiry)"""
        key = f"session:{whatsapp_id}"
        result = await self.redis.delete(key)
        return result > 0
    
    async def cleanup_expired_sessions(self) -> int:
        """Cleanup expired sessions (Redis TTL handles this automatically)"""
        # Redis automatically expires keys with TTL
        # This method is for manual cleanup if needed
        return 0
    
    def _create_default_session(self, whatsapp_id: str) -> Dict[str, Any]:
        """Create default session structure"""
        return {
            "session_id": f"sess_{whatsapp_id}_{datetime.utcnow().timestamp()}",
            "user_id": whatsapp_id,
            "consent": {
                "granted": False,
                "timestamp": None,
                "version": settings.consent_version
            },
            "state": {
                "name": None,
                "service": None,
                "current_step": "CONSENT_PENDING",
                "collected_data": {},
                "message_count": 0,
                "frustration_score": 0.0,
                "language_detected": "id"
            },
            "rate_limit": {
                "messages_last_hour": 0,
                "last_message_at": None
            },
            "handover": {
                "attempted": False,
                "escalated_to": None,
                "reason": None
            },
            "metadata": {
                "created_at": datetime.utcnow().isoformat(),
                "expires_at": (datetime.utcnow() + self.session_ttl).isoformat(),
                "compliance_version": "2026.1"
            }
        }
    
    async def initialize_session(self, whatsapp_id: str) -> Dict[str, Any]:
        """Initialize a new session"""
        session = self._create_default_session(whatsapp_id)
        await self.set_session(whatsapp_id, session)
        return session


# Global instance
state_manager = StateManager()
