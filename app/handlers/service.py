"""
Service Handler for WhatsApp Bot v2026
Manages service selection and data collection flow
"""

from typing import Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.models import Conversation
from app.utils.validators import sanitize_input, extract_name, extract_location
from app.utils.logger import logger


class ServiceHandler:
    """Handle service selection and data collection"""
    
    SERVICE_MENU = """Silakan pilih layanan yang Anda butuhkan:

1. 🎵 DJ Services - Booking DJ untuk event
2. 📦 Product Info - Informasi produk dan harga
3. 💬 General Support - Bantuan umum

Balas dengan angka 1, 2, atau 3"""
    
    SERVICES = {
        "1": {
            "name": "DJ Services",
            "prompt": "Great! Untuk booking DJ, mohon informasikan:\n- Nama Anda\n- Tanggal event\n- Lokasi event\n- Jenis acara (wedding, party, corporate, dll)",
            "data_fields": ["name", "event_date", "location", "event_type"]
        },
        "2": {
            "name": "Product Info",
            "prompt": "Baik! Produk apa yang Anda minati?\n\nKetik nama produk atau kategori yang ingin Anda ketahui.",
            "data_fields": ["product_interest"]
        },
        "3": {
            "name": "General Support",
            "prompt": "Tentu, ada yang bisa kami bantu?\nSilakan jelaskan pertanyaan atau kendala Anda.",
            "data_fields": ["support_query"]
        }
    }
    
    def __init__(self, db_session: AsyncSession):
        self.db = db_session
    
    async def get_service_menu(self) -> str:
        """Return service menu message"""
        return self.SERVICE_MENU
    
    async def process_service_selection(
        self, 
        conversation: Conversation, 
        selection: str
    ) -> Dict[str, Any]:
        """Process user's service selection"""
        selection = sanitize_input(selection).strip()
        
        if selection not in self.SERVICES:
            return {
                "success": False,
                "error": "Invalid selection",
                "message": "Mohon pilih dengan mengetik angka 1, 2, atau 3",
                "next_action": "retry_service"
            }
        
        service = self.SERVICES[selection]
        
        # Update conversation state
        conversation.current_state = f"COLLECTING_{selection}"
        conversation.collected_data = conversation.collected_data or {}
        conversation.collected_data["selected_service"] = service["name"]
        conversation.collected_data["service_code"] = selection
        
        await self.db.commit()
        
        logger.info("service_selected", 
                   conversation_id=conversation.id,
                   service=service["name"])
        
        return {
            "success": True,
            "service": service,
            "message": service["prompt"],
            "next_action": "collect_data",
            "data_fields": service["data_fields"]
        }
    
    async def collect_data(
        self,
        conversation: Conversation,
        user_message: str,
        current_field: str = None
    ) -> Dict[str, Any]:
        """Collect data from user based on service requirements"""
        collected = conversation.collected_data or {}
        service_code = collected.get("service_code")
        
        if not service_code or service_code not in self.SERVICES:
            return {
                "success": False,
                "error": "No active service selection",
                "next_action": "show_services"
            }
        
        service = self.SERVICES[service_code]
        fields = service["data_fields"]
        
        # Simple collection: store all remaining info
        # In production, this would be more sophisticated with field-by-field collection
        
        if service_code == "1":  # DJ Services
            # Try to extract structured data
            name = extract_name(user_message)
            location = extract_location(user_message)
            
            if name:
                collected["name"] = name
            if location:
                collected["location"] = location
            
            # Store raw message for other fields
            collected["raw_message"] = user_message
            
            # Check if we have enough info
            if name and location:
                conversation.current_state = "DATA_COMPLETE"
                next_action = "confirm_booking"
                message = f"""Terima kasih {name}! 

Informasi booking Anda:
- Layanan: DJ Services
- Lokasi: {location}
- Detail: {user_message}

Tim kami akan segera menghubungi Anda untuk konfirmasi lebih lanjut.
Ada informasi tambahan yang ingin disampaikan?"""
            else:
                message = """Terima kasih! Mohon lengkapi informasi berikut:
- Nama lengkap
- Tanggal event
- Lokasi event
- Jenis acara

Silakan kirimkan detail lengkapnya."""
                next_action = "continue_collection"
        
        elif service_code == "2":  # Product Info
            collected["product_interest"] = user_message
            conversation.current_state = "DATA_COMPLETE"
            
            message = f"""Terima kasih atas minat Anda pada: {user_message}

Berikut informasi produk kami:
📋 Katalog lengkap: https://yourcompany.com/catalog
💰 Price list: https://yourcompany.com/pricing

Ada produk spesifik yang ingin Anda tanyakan?"""
            next_action = "provide_info"
        
        elif service_code == "3":  # General Support
            collected["support_query"] = user_message
            conversation.current_state = "SUPPORT_PENDING"
            
            message = """Terima kasih telah menghubungi support.

Pertanyaan Anda telah tercatat. Tim kami akan merespons dalam waktu 1x24 jam.

Untuk urgensi tinggi, silakan hubungi:
📧 Email: support@company.com
📱 WhatsApp: +62xxx-xxxx-xxxx"""
            next_action = "acknowledge_support"
        
        conversation.collected_data = collected
        await self.db.commit()
        
        return {
            "success": True,
            "message": message,
            "next_action": next_action,
            "collected_data": collected
        }
