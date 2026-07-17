"""
Main bot logic for WhatsApp Bot v2026
Orchestrates all handlers and compliance checks
"""

from typing import Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy import select

from app.db.models import User, Conversation, MessageLog
from app.handlers.consent import ConsentHandler
from app.handlers.service import ServiceHandler
from app.handlers.handover import HandoverHandler
from app.compliance import ComplianceLayer
from app.state_manager import state_manager
from app.utils.validators import detect_frustration_signals, sanitize_input
from app.utils.logger import log_message_received, log_message_sent, logger


class WhatsAppBot:
    """Main bot orchestrator"""
    
    def __init__(self, db_session_factory: async_sessionmaker):
        self.db_factory = db_session_factory
    
    async def process_message(
        self,
        whatsapp_id: str,
        phone_number: str,
        message_text: str,
        user_ip: str = None
    ) -> Dict[str, Any]:
        """Process incoming WhatsApp message"""
        
        async with self.db_factory() as db:
            # Initialize handlers
            consent_handler = ConsentHandler(db)
            service_handler = ServiceHandler(db)
            handover_handler = HandoverHandler(db)
            compliance = ComplianceLayer(db)
            
            # Sanitize input
            message_text = sanitize_input(message_text)
            
            # Get or create user
            result = await db.execute(
                select(User).where(User.whatsapp_id == whatsapp_id)
            )
            user = result.scalar_one_or_none()
            
            if not user:
                # New user - start consent flow
                consent_message = await consent_handler.request_consent(
                    whatsapp_id, phone_number, user_ip
                )
                return {
                    "response": consent_message,
                    "message_type": "template",
                    "template_name": "welcome_consent"
                }
            
            # Log inbound message
            log_message_received(whatsapp_id, message_text)
            
            # Check rate limit
            is_allowed, msg_count = await compliance.check_rate_limit(user.id)
            if not is_allowed:
                return {
                    "response": """Mohon maaf kak, untuk memastikan layanan optimal, 
silakan tunggu beberapa saat sebelum mengirim pesan lagi.""",
                    "message_type": "text",
                    "throttled": True
                }
            
            # Record message for rate limiting
            await compliance.record_message(user.id)
            
            # Detect frustration signals
            has_frustration, signals = detect_frustration_signals(message_text)
            if has_frustration:
                frustration_score = await state_manager.increment_frustration(whatsapp_id)
                
                # Check if handover needed
                if frustration_score >= 3:
                    handover_result = await handover_handler.detect_and_handle_frustration(
                        conversation=None,  # Will be fetched
                        user=user,
                        frustration_score=frustration_score,
                        signals=signals
                    )
                    if handover_result:
                        return {
                            "response": handover_result["message"] + "\n\n" + handover_result["confirmation"],
                            "message_type": "text",
                            "handover_initiated": True
                        }
            else:
                # Reset frustration on normal message
                await state_manager.reset_frustration(whatsapp_id)
            
            # Check consent status
            consent_status = await consent_handler.get_consent_status(whatsapp_id)
            
            if not consent_status["has_consent"]:
                # Pending consent
                result = await consent_handler.process_consent_response(
                    whatsapp_id, message_text, user_ip
                )
                
                if result["next_action"] == "end_session":
                    return {
                        "response": result["message"],
                        "message_type": "text",
                        "session_ended": True
                    }
                elif result["next_action"] == "retry_consent":
                    return {
                        "response": result["message"],
                        "message_type": "text"
                    }
                elif result["next_action"] == "show_services":
                    # Show service menu after consent
                    service_menu = await service_handler.get_service_menu()
                    return {
                        "response": result["message"] + "\n\n" + service_menu,
                        "message_type": "template",
                        "template_name": "service_menu"
                    }
            
            # User has consent - process based on conversation state
            # Get conversation
            conv_result = await db.execute(
                select(Conversation).where(Conversation.user_id == user.id)
                .order_by(Conversation.created_at.desc())
            )
            conversation = conv_result.scalars().first()
            
            if not conversation:
                # No existing conversation - show services
                service_menu = await service_handler.get_service_menu()
                return {
                    "response": service_menu,
                    "message_type": "template",
                    "template_name": "service_menu"
                }
            
            # Check 24-hour window
            within_window = await compliance.check_24h_window(conversation)
            
            if not within_window:
                # Outside 24h window - must use template
                return {
                    "response": """Halo! Sudah lebih dari 24 jam sejak pesan terakhir Anda.
                    
Untuk melanjutkan, silakan pilih layanan:""",
                    "message_type": "template",
                    "template_name": "session_expired"
                }
            
            # Process based on current state
            state = conversation.current_state
            
            if state == "CONSENT_PENDING":
                service_menu = await service_handler.get_service_menu()
                return {
                    "response": service_menu,
                    "message_type": "template",
                    "template_name": "service_menu"
                }
            elif state.startswith("COLLECTING_"):
                # Collecting data for service
                result = await service_handler.collect_data(
                    conversation, message_text
                )
                return {
                    "response": result["message"],
                    "message_type": "text"
                }
            elif state == "SUPPORT_PENDING":
                return {
                    "response": """Terima kasih atas kesabaran Anda.
Tim support kami akan segera merespons pertanyaan Anda.""",
                    "message_type": "text"
                }
            else:
                # Default - show service menu
                service_menu = await service_handler.get_service_menu()
                return {
                    "response": service_menu,
                    "message_type": "template",
                    "template_name": "service_menu"
                }
