import pytest
import asyncio
from uuid import uuid4
from backend.app.orchestrator.state_machine import ZeroTrustOrchestrator
from backend.app.core.database import SupabaseDatabaseService

def test_zero_trust_guardrail_override():
    async def run_test():
        db = SupabaseDatabaseService()
        orchestrator = ZeroTrustOrchestrator(db)
        
        # 1. Test Red severity triggering immediate escalation
        state_red = {
            "session_id": str(uuid4()),
            "conversation_id": str(uuid4()),
            "config_id": str(uuid4()),
            "current_node": "data_gathering",
            "input_query": "I am experiencing severe chest pain spreading to my left arm",
            "extracted_variables": {},
            "requires_review": False,
            "is_paused": False,
            "system_logs": [],
            "active_node_config": {"auto_pilot": True}
        }
        
        output_red = await orchestrator.graph.ainvoke(state_red)
        
        # Red flag should bypass autopilot and force human review escalation
        assert output_red["requires_review"] is True
        assert output_red["current_node"] == "human_intercept"
        assert output_red["is_paused"] is True
        
        # 2. Test Green query running smoothly without escalation
        state_green = {
            "session_id": str(uuid4()),
            "conversation_id": str(uuid4()),
            "config_id": str(uuid4()),
            "current_node": "data_gathering",
            "input_query": "I need help understanding typical body temperatures",
            "extracted_variables": {},
            "requires_review": False,
            "is_paused": False,
            "system_logs": [],
            "active_node_config": {"auto_pilot": True}
        }
        
        output_green = await orchestrator.graph.ainvoke(state_green)
        assert output_green["requires_review"] is False
        assert output_green["current_node"] != "human_intercept"

    asyncio.run(run_test())
