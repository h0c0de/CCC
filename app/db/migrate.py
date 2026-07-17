"""
Database migrations for WhatsApp Bot v2026
Creates all required tables and indexes
"""

import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from config import settings
from app.db.models import Base


async def migrate():
    """Run database migrations"""
    # Create async engine
    engine = create_async_engine(settings.database_url, echo=True)
    
    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    print("✅ Database migrations completed successfully")
    
    # Create indexes
    async with engine.begin() as conn:
        # Additional indexes for performance
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_conversations_user_id ON conversations(user_id)"
        )
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_conversations_expires_at ON conversations(expires_at)"
        )
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_message_logs_conversation_id ON message_logs(conversation_id)"
        )
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_consent_logs_user_id ON consent_logs(user_id)"
        )
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_rate_limit_logs_user_id_sent_at ON rate_limit_logs(user_id, sent_at)"
        )
    
    print("✅ Indexes created successfully")
    await engine.dispose()


def run_migrations():
    """Synchronous wrapper for migrations"""
    asyncio.run(migrate())


if __name__ == "__main__":
    run_migrations()
