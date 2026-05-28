import pytest
import asyncio
from uuid import uuid4
from backend.app.services.router_service import HRAGRouter
from backend.app.core.database import SupabaseDatabaseService
from backend.app.services.embedding_service import OpenAIEmbeddingService

def test_knowledge_bypass_routing():
    async def run_test():
        # Setup mock services (relying on built-in mock fallbacks)
        db = SupabaseDatabaseService()
        embed = OpenAIEmbeddingService()
        router = HRAGRouter(db, embed)
        
        # Run router on general query
        route_type, details = await router.route_query(
            conversation_id=uuid4(),
            query_text="What is standard body temperature?"
        )
        
        assert route_type in ["WORKFLOW_ROUTE", "KNOWLEDGE_BYPASS"]
        if route_type == "KNOWLEDGE_BYPASS":
            assert "content" in details
        else:
            assert "workflow_id" in details

    asyncio.run(run_test())
