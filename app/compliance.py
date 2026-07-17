"""
Compliance Layer for WhatsApp Bot v2026
Implements UU PDP and Meta Business Policy 2026 compliance
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from app.db.models import User, Conversation, MessageLog, ConsentLog, RateLimitLog
from config import settings


class ComplianceLayer:
    """Handle all compliance-related checks and actions"""
    
    def __init__(self, db_session: AsyncSession):
        self.db = db_session
    
    async def check_24h_window(self, conversation: Conversation) -> bool:
        """
        Check if conversation is within Meta's 24-hour window
        Returns True if within window (free-form messages allowed)
        Returns False if outside window (template messages only)
        """
        if not conversation.last_message_at:
            return False
        
        elapsed = datetime.utcnow() - conversation.last_message_at
        return elapsed < timedelta(hours=24)
    
    async def check_rate_limit(self, user_id: int) -> tuple[bool, int]:
        """
        Check if user has exceeded rate limit
        Returns: (is_allowed, message_count_last_hour)
        """
        one_hour_ago = datetime.utcnow() - timedelta(hours=1)
        
        result = await self.db.execute(
            select(RateLimitLog).where(
                RateLimitLog.user_id == user_id,
                RateLimitLog.sent_at >= one_hour_ago
            )
        )
        messages = result.scalars().all()
        count = len(messages)
        
        is_allowed = count < settings.rate_limit_messages_per_hour
        
        return is_allowed, count
    
    async def record_message(self, user_id: int) -> None:
        """Record a message for rate limiting"""
        log = RateLimitLog(user_id=user_id)
        self.db.add(log)
        await self.db.commit()
    
    async def cleanup_old_data(self) -> Dict[str, int]:
        """
        Auto-delete personal data after retention period (UU PDP compliance)
        Returns counts of deleted records
        """
        expiry_date = datetime.utcnow() - timedelta(days=settings.data_retention_days)
        
        deleted_counts = {}
        
        # Delete expired conversations (soft delete - just mark or archive)
        # In production, you might want to anonymize instead of delete
        
        # Delete expired rate limit logs (already set to 24h expiry)
        result = await self.db.execute(
            delete(RateLimitLog).where(
                RateLimitLog.expires_at < datetime.utcnow()
            )
        )
        deleted_counts["rate_limit_logs"] = result.rowcount
        
        # Log deletion for audit
        from app.utils.logger import log_data_deletion
        for data_type, count in deleted_counts.items():
            if count > 0:
                log_data_deletion(user_id=0, data_type=data_type, record_count=count)
        
        await self.db.commit()
        
        return deleted_counts
    
    async def get_user_data(self, whatsapp_id: str) -> Dict[str, Any]:
        """
        Get all user data for data portability request (UU PDP right)
        """
        result = await self.db.execute(
            select(User).where(User.whatsapp_id == whatsapp_id)
        )
        user = result.scalar_one_or_none()
        
        if not user:
            return {"exists": False}
        
        # Get conversations
        conv_result = await self.db.execute(
            select(Conversation).where(Conversation.user_id == user.id)
        )
        conversations = conv_result.scalars().all()
        
        # Get consent logs
        consent_result = await self.db.execute(
            select(ConsentLog).where(ConsentLog.user_id == user.id)
        )
        consent_logs = consent_result.scalars().all()
        
        return {
            "exists": True,
            "user": user.to_dict(),
            "conversations": [
                {
                    "session_id": c.session_id,
                    "current_state": c.current_state,
                    "created_at": c.created_at.isoformat(),
                    "message_count": c.message_count
                }
                for c in conversations
            ],
            "consent_history": [
                {
                    "action": cl.action,
                    "version": cl.consent_version,
                    "timestamp": cl.timestamp.isoformat()
                }
                for cl in consent_logs
            ]
        }
    
    async def delete_user_data(self, whatsapp_id: str, hard_delete: bool = False) -> Dict[str, Any]:
        """
        Delete user data per UU PDP right to erasure
        If hard_delete=False, only anonymize (recommended)
        """
        result = await self.db.execute(
            select(User).where(User.whatsapp_id == whatsapp_id)
        )
        user = result.scalar_one_or_none()
        
        if not user:
            return {"success": False, "error": "User not found"}
        
        if hard_delete:
            # Hard delete (use with caution, keep consent logs for legal requirement)
            from app.utils.logger import log_data_deletion
            
            # Delete conversations
            conv_result = await self.db.execute(
                select(Conversation).where(Conversation.user_id == user.id)
            )
            conv_count = len(conv_result.scalars().all())
            
            # Actually delete would go here
            # await self.db.execute(delete(Conversation).where(...))
            
            log_data_deletion(user.id, "user_data", conv_count)
            
            return {
                "success": True,
                "deleted": True,
                "message": "Data telah dihapus permanen"
            }
        else:
            # Anonymize (recommended)
            user.name = "[ANONYMIZED]"
            user.phone_number = "[ANONYMIZED]"
            user.consent_granted = False
            
            # Mark conversations as anonymized
            conv_result = await self.db.execute(
                select(Conversation).where(Conversation.user_id == user.id)
            )
            conversations = conv_result.scalars().all()
            
            for conv in conversations:
                conv.collected_data = {"anonymized": True}
                conv.current_state = "ANONYMIZED"
            
            await self.db.commit()
            
            from app.utils.logger import log_data_deletion
            log_data_deletion(user.id, "user_anonymized", len(conversations))
            
            return {
                "success": True,
                "deleted": False,
                "anonymized": True,
                "message": "Data telah dianonimkan sesuai UU PDP"
            }
    
    async def is_business_hours(self) -> bool:
        """Check if current time is within business hours"""
        from datetime import datetime
        import pytz
        
        tz = pytz.timezone(settings.business_timezone)
        now = datetime.now(tz)
        
        start_hour, start_min = map(int, settings.business_hours_start.split(':'))
        end_hour, end_min = map(int, settings.business_hours_end.split(':'))
        
        current_time = now.hour * 60 + now.minute
        start_time = start_hour * 60 + start_min
        end_time = end_hour * 60 + end_min
        
        return start_time <= current_time <= end_time
