"""
Consent Handler for WhatsApp Bot v2026
Manages UU PDP compliance consent flow
"""

from datetime import datetime
from typing import Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.models import User, ConsentLog
from app.utils.logger import log_consent_action
from app.utils.validators import is_consent_affirmative, is_consent_negative, sanitize_input
from config import settings


class ConsentHandler:
    """Handle consent management per UU PDP Pasal 6"""
    
    CONSENT_MESSAGE = """Halo! Sebelum melanjutkan, dengan menggunakan layanan ini Anda menyetujui:

1. Pengumpulan data untuk keperluan layanan
2. Penyimpanan data maksimal 30 hari
3. Data tidak dibagikan ke pihak ketiga

Balas 'SETUJU' untuk melanjutkan atau 'BATAL' untuk berhenti."""
    
    REFUSAL_MESSAGE = """Baik, terima kasih. Jika butuh bantuan, silakan hubungi kami di {contact}"""
    
    WELCOME_MESSAGE = """Terima kasih telah menyetujui syarat layanan. 
Silakan pilih layanan yang Anda butuhkan:"""
    
    def __init__(self, db_session: AsyncSession):
        self.db = db_session
    
    async def get_consent_status(self, whatsapp_id: str) -> Dict[str, Any]:
        """Get current consent status for a user"""
        result = await self.db.execute(
            select(User).where(User.whatsapp_id == whatsapp_id)
        )
        user = result.scalar_one_or_none()
        
        if not user:
            return {
                "has_consent": False,
                "consent_granted": False,
                "consent_timestamp": None,
                "consent_version": None,
                "is_valid": False
            }
        
        is_valid = user.is_consent_valid()
        
        return {
            "has_consent": user.consent_granted,
            "consent_granted": user.consent_granted,
            "consent_timestamp": user.consent_timestamp.isoformat() if user.consent_timestamp else None,
            "consent_version": user.consent_version,
            "is_valid": is_valid
        }
    
    async def request_consent(self, whatsapp_id: str, phone_number: str, user_ip: str = None) -> str:
        """Send consent request message"""
        # Create or update user record
        result = await self.db.execute(
            select(User).where(User.whatsapp_id == whatsapp_id)
        )
        user = result.scalar_one_or_none()
        
        if not user:
            user = User(
                whatsapp_id=whatsapp_id,
                phone_number=phone_number,
                consent_ip=user_ip
            )
            self.db.add(user)
        else:
            user.consent_ip = user_ip
        
        await self.db.commit()
        await self.db.refresh(user)
        
        log_consent_action(user.id, "requested", {"ip": user_ip})
        
        return self.CONSENT_MESSAGE
    
    async def process_consent_response(
        self, 
        whatsapp_id: str, 
        response_text: str,
        user_ip: str = None,
        user_agent: str = None
    ) -> Dict[str, Any]:
        """Process user's consent response"""
        response_clean = sanitize_input(response_text).lower()
        
        result = await self.db.execute(
            select(User).where(User.whatsapp_id == whatsapp_id)
        )
        user = result.scalar_one_or_none()
        
        if not user:
            return {
                "success": False,
                "error": "User not found",
                "next_action": "error"
            }
        
        # Check for affirmative consent
        if is_consent_affirmative(response_clean):
            user.consent_granted = True
            user.consent_timestamp = datetime.utcnow()
            user.consent_version = settings.consent_version
            
            # Log consent grant
            consent_log = ConsentLog(
                user_id=user.id,
                action="granted",
                consent_version=settings.consent_version,
                ip_address=user_ip,
                user_agent=user_agent
            )
            self.db.add(consent_log)
            
            await self.db.commit()
            await self.db.refresh(user)
            
            log_consent_action(user.id, "granted", {
                "version": settings.consent_version,
                "ip": user_ip
            })
            
            return {
                "success": True,
                "consent_granted": True,
                "message": self.WELCOME_MESSAGE,
                "next_action": "show_services"
            }
        
        # Check for refusal
        elif is_consent_negative(response_clean):
            user.consent_granted = False
            
            # Log consent refusal
            consent_log = ConsentLog(
                user_id=user.id,
                action="refused",
                consent_version=settings.consent_version,
                ip_address=user_ip,
                user_agent=user_agent
            )
            self.db.add(consent_log)
            
            await self.db.commit()
            
            log_consent_action(user.id, "refused", {"ip": user_ip})
            
            return {
                "success": True,
                "consent_granted": False,
                "message": self.REFUSAL_MESSAGE.format(contact=settings.handover_email),
                "next_action": "end_session"
            }
        
        # Invalid response - re-show consent message
        else:
            return {
                "success": False,
                "error": "Invalid response",
                "message": "Mohon balas dengan 'SETUJU' atau 'BATAL'",
                "next_action": "retry_consent"
            }
    
    async def withdraw_consent(self, whatsapp_id: str) -> Dict[str, Any]:
        """Allow user to withdraw consent (UU PDP right)"""
        result = await self.db.execute(
            select(User).where(User.whatsapp_id == whatsapp_id)
        )
        user = result.scalar_one_or_none()
        
        if not user:
            return {
                "success": False,
                "error": "User not found"
            }
        
        user.consent_granted = False
        
        # Log withdrawal
        consent_log = ConsentLog(
            user_id=user.id,
            action="withdrawn",
            consent_version=user.consent_version or "unknown",
        )
        self.db.add(consent_log)
        
        await self.db.commit()
        
        log_consent_action(user.id, "withdrawn")
        
        return {
            "success": True,
            "message": "Persetujuan Anda telah ditarik. Data Anda akan dihapus sesuai kebijakan retensi."
        }
