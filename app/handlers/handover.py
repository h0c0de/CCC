"""
Handover Handler for WhatsApp Bot v2026
Manages escalation to human agents
"""

from typing import Dict, Any, Optional
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Conversation, User
from app.utils.logger import log_handover_escalated, log_frustration_detected
from config import settings


class HandoverHandler:
    """Handle escalation to human agents"""
    
    HANDOVER_MESSAGE = """Mohon maaf atas ketidaknyamanan Anda. 
Saya akan langsung sambungkan Anda dengan tim kami. 
Mohon tunggu sebentar ya."""
    
    HANDOVER_CONFIRMATION = """✅ Anda telah dihubungkan dengan tim support kami.
    
Estimasi waktu respons: < 15 menit
Agent: {agent_name}
Ticket ID: {ticket_id}

Terima kasih atas kesabaran Anda."""
    
    def __init__(self, db_session: AsyncSession):
        self.db = db_session
    
    async def escalate_to_human(
        self,
        conversation: Conversation,
        user: User,
        reason: str,
        priority: str = "normal",
        agent_email: str = None
    ) -> Dict[str, Any]:
        """Escalate conversation to human agent"""
        
        # Update conversation record
        conversation.handover_attempted = True
        conversation.handover_reason = reason
        conversation.current_state = "HANDOVER_PENDING"
        
        # Generate ticket ID
        ticket_id = f"TICKET-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{conversation.id}"
        conversation.handover_escalated_to = agent_email or settings.handover_email
        
        await self.db.commit()
        
        # Log the handover
        log_handover_escalated(
            user_id=user.id,
            reason=reason,
            escalated_to=conversation.handover_escalated_to
        )
        
        # In production, this would send notification to human agent
        # via email, Slack, or internal system
        await self._notify_agent(conversation, user, reason, priority)
        
        return {
            "success": True,
            "message": self.HANDOVER_MESSAGE,
            "confirmation": self.HANDOVER_CONFIRMATION.format(
                agent_name="Support Team",
                ticket_id=ticket_id
            ),
            "ticket_id": ticket_id,
            "escalated_to": conversation.handover_escalated_to,
            "priority": priority
        }
    
    async def detect_and_handle_frustration(
        self,
        conversation: Conversation,
        user: User,
        frustration_score: float,
        signals: list
    ) -> Optional[Dict[str, Any]]:
        """Check if frustration threshold is exceeded and handle handover"""
        
        if frustration_score >= settings.frustration_threshold:
            log_frustration_detected(
                user_id=user.id,
                score=frustration_score,
                reason=f"Frustration signals: {', '.join(signals)}"
            )
            
            return await self.escalate_to_human(
                conversation=conversation,
                user=user,
                reason=f"Frustration detected (score: {frustration_score}). Signals: {signals}",
                priority="high"
            )
        
        return None
    
    async def _notify_agent(
        self,
        conversation: Conversation,
        user: User,
        reason: str,
        priority: str
    ):
        """Notify human agent about handover (placeholder for integration)"""
        # In production, integrate with:
        # - Email service (SendGrid, SES)
        # - Slack webhook
        # - Internal ticketing system
        # - CRM system
        
        logger_data = {
            "conversation_id": conversation.id,
            "user_whatsapp_id": user.whatsapp_id,
            "reason": reason,
            "priority": priority,
            "agent_email": conversation.handover_escalated_to,
            "collected_data": conversation.collected_data
        }
        
        # Log notification attempt
        from app.utils.logger import logger
        logger.info("agent_notification_sent", **logger_data)
        
        # TODO: Implement actual notification via preferred channel
        # Example: await slack_webhook.send(message)
        # Example: await email_service.send(to=agent_email, subject=..., body=...)
    
    async def cancel_handover(self, conversation: Conversation) -> Dict[str, Any]:
        """Cancel pending handover if user wants to continue with bot"""
        
        if not conversation.handover_attempted:
            return {
                "success": False,
                "error": "No active handover to cancel"
            }
        
        conversation.current_state = "ACTIVE"
        conversation.handover_escalated_to = None
        
        await self.db.commit()
        
        return {
            "success": True,
            "message": "Baik, saya akan继续 membantu Anda. Ada yang bisa saya bantu?"
        }
