"""
Main entry point for WhatsApp Bot v2026
FastAPI application with WhatsApp Cloud API webhook
"""

from fastapi import FastAPI, Request, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy import text
import httpx

from config import settings
from app.bot import WhatsAppBot
from app.db.models import Base
from app.utils.logger import logger


# Create FastAPI app
app = FastAPI(
    title="WhatsApp Auto-Response Bot v2026",
    description="Compliant WhatsApp Business API bot with UU PDP support",
    version="2026.1.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Database setup
engine = create_async_engine(settings.database_url, echo=False)
async_session_factory = async_sessionmaker(engine, expire_on_commit=False)


# Initialize bot
bot = WhatsAppBot(async_session_factory)


@app.on_event("startup")
async def startup():
    """Initialize on startup"""
    logger.info("bot_starting", version="2026.1.0")
    
    # Verify database connection
    async with engine.begin() as conn:
        await conn.execute(text("SELECT 1"))
    
    logger.info("database_connected")
    logger.info("bot_ready")


@app.on_event("shutdown")
async def shutdown():
    """Cleanup on shutdown"""
    await engine.dispose()
    logger.info("bot_shutdown")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "version": "2026.1.0",
        "compliance": "UU_PDP_2026_Meta"
    }


@app.get(settings.webhook_path)
async def verify_webhook(request: Request):
    """Verify WhatsApp webhook (GET request from Meta)"""
    
    params = dict(request.query_params)
    
    # Verify mode and token
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")
    
    if mode == "subscribe" and token == settings.meta_verify_token:
        logger.info("webhook_verified")
        return int(challenge) if challenge.isdigit() else challenge
    
    logger.warning("webhook_verification_failed", params=params)
    raise HTTPException(status_code=403, detail="Verification failed")


@app.post(settings.webhook_path)
async def handle_webhook(request: Request):
    """Handle incoming WhatsApp messages (POST from Meta)"""
    
    try:
        payload = await request.json()
        
        # Extract message data
        if "entry" not in payload:
            raise HTTPException(status_code=400, detail="Invalid payload")
        
        entry = payload["entry"][0]
        changes = entry.get("changes", [])[0]
        value = changes.get("value", {})
        
        # Get message details
        messages = value.get("messages", [])
        contacts = value.get("contacts", [])
        
        if not messages or not contacts:
            return {"status": "ignored"}
        
        message = messages[0]
        contact = contacts[0]
        
        whatsapp_id = contact.get("wa_id")
        phone_number = contact.get("profile", {}).get("phone_number", "")
        message_text = message.get("text", {}).get("body", "")
        message_type = message.get("type")
        
        # Only handle text messages for now
        if message_type != "text":
            return {"status": "ignored_non_text"}
        
        logger.info("message_received", 
                   whatsapp_id=whatsapp_id[:5] + "***",
                   message_type=message_type)
        
        # Process message through bot
        response_data = await bot.process_message(
            whatsapp_id=whatsapp_id,
            phone_number=phone_number,
            message_text=message_text,
            user_ip=request.client.host if request.client else None
        )
        
        # Send response via WhatsApp API
        if response_data.get("response"):
            await send_whatsapp_message(
                recipient=whatsapp_id,
                message=response_data["response"],
                message_type=response_data.get("message_type", "text")
            )
        
        return {"status": "processed"}
    
    except Exception as e:
        logger.error("webhook_error", error=str(e))
        raise HTTPException(status_code=500, detail="Processing error")


async def send_whatsapp_message(
    recipient: str,
    message: str,
    message_type: str = "text"
):
    """Send message via WhatsApp Cloud API"""
    
    url = f"https://graph.facebook.com/v17.0/{settings.meta_phone_number_id}/messages"
    
    headers = {
        "Authorization": f"Bearer {settings.meta_access_token}",
        "Content-Type": "application/json"
    }
    
    if message_type == "text":
        payload = {
            "messaging_product": "whatsapp",
            "to": recipient,
            "type": "text",
            "text": {"body": message}
        }
    elif message_type == "template":
        # For template messages, use pre-approved template
        # This is a simplified example - production needs full template structure
        payload = {
            "messaging_product": "whatsapp",
            "to": recipient,
            "type": "template",
            "template": {
                "name": "generic_template",
                "language": {"code": "id"},
                "components": [
                    {
                        "type": "body",
                        "parameters": [
                            {"type": "text", "text": message}
                        ]
                    }
                ]
            }
        }
    else:
        # Default to text
        payload = {
            "messaging_product": "whatsapp",
            "to": recipient,
            "type": "text",
            "text": {"body": message}
        }
    
    async with httpx.AsyncClient() as client:
        response = await client.post(url, json=payload, headers=headers)
        
        if response.status_code != 200:
            logger.error("whatsapp_send_failed", 
                        status=response.status_code,
                        response=response.text)
        else:
            logger.info("whatsapp_message_sent", recipient=recipient[:5] + "***")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=True
    )
