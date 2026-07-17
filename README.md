# WhatsApp Auto-Response Bot v2026
# Compliance: Meta Business Policy 2026 + UU PDP Indonesia

A production-ready WhatsApp Business API bot with full compliance for Indonesian data protection laws (UU PDP) and Meta's 2026 business policies.

## Features

### ✅ Compliance Features
- **UU PDP Consent Management** (Pasal 6)
- **24-Hour Session Window** tracking
- **30-Day Data Retention** auto-deletion
- **Audit Trail** logging
- **Privacy Policy** integration

### ✅ Safety & Anti-Spam
- **Rate Limiting** (20 messages/hour)
- **Frustration Detection** (auto-handover)
- **Multi-language Support** (ID/EN)
- **Spam Protection**

### ✅ Architecture
- **Cloud API** (Official Meta)
- **Redis** for session state
- **PostgreSQL** for persistent data
- **Webhook** for real-time processing

## Prerequisites

- Meta Business Account (verified)
- WhatsApp Business Profile (complete)
- Approved template messages (minimum 3)
- Published Privacy Policy URL
- Signed Data Processing Agreement
- Dedicated phone number (NOT on personal WA)
- Dedicated IP for webhook

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your credentials

# Run database migrations
python -m app.db.migrate

# Start the bot
python main.py
```

## Project Structure

```
├── main.py                 # Entry point
├── config.py              # Configuration management
├── requirements.txt       # Python dependencies
├── .env.example          # Environment template
├── app/
│   ├── __init__.py
│   ├── bot.py            # Main bot logic
│   ├── compliance.py     # UU PDP & Meta compliance
│   ├── state_manager.py  # Redis state management
│   ├── rate_limiter.py   # Rate limiting & spam protection
│   ├── frustration.py    # Frustration detection
│   ├── language.py       # Language detection
│   ├── templates.py      # Template message definitions
│   ├── handlers/
│   │   ├── __init__.py
│   │   ├── consent.py    # Consent flow handler
│   │   ├── service.py    # Service selection handler
│   │   └── handover.py   # Human handover handler
│   ├── db/
│   │   ├── __init__.py
│   │   ├── models.py     # SQLAlchemy models
│   │   └── migrate.py    # Database migrations
│   └── utils/
│       ├── __init__.py
│       ├── logger.py     # Logging utilities
│       └── validators.py # Input validation
└── tests/
    ├── __init__.py
    ├── test_compliance.py
    ├── test_bot.py
    └── test_handlers.py
```

## Template Messages Required

1. `welcome_consent` - Consent request (REQUIRED FIRST)
2. `service_menu` - Service options with buttons
3. `data_collection_prompt` - Generic data request
4. `handover_notification` - Human agent connection
5. `session_expired` - 24-hour window reminder
6. `out_of_hours` - Outside business hours

## Compliance Notes

### UU PDP (Indonesia)
- Explicit consent required before data collection
- Maximum 30-day data retention for personal data
- Users can withdraw consent anytime ("BATAL")
- Anonymized analytics kept for 5 years

### Meta Business Policy 2026
- First message MUST be approved template
- After 24h silence, only templates allowed
- Rate limiting enforced (20 msg/hour)
- Handover to human on frustration detection

## License

MIT License - See LICENSE file

## Support

For issues or questions, please contact support@yourcompany.com
