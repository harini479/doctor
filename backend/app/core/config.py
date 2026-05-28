import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "https://your-supabase-url.supabase.co")
    SUPABASE_KEY: str = os.getenv("SUPABASE_KEY", "your-supabase-anon-key")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "mock-openai-key")
    N8N_ESCALATION_WEBHOOK_URL: str = os.getenv("N8N_ESCALATION_WEBHOOK_URL", "http://localhost:5678/webhook/safety-escalation")
    KNOWLEDGE_SATURATION_THRESHOLD: float = 0.90
    GUARDRAIL_SEVERITY_THRESHOLD: str = "YELLOW" # Escalates on YELLOW or RED

settings = Settings()
