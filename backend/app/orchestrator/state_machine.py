import httpx
from typing import Dict, Any, List, TypedDict, Optional
from uuid import UUID
from langgraph.graph import StateGraph, END
from backend.app.core.config import settings
from backend.app.core.database import DatabaseService

class GraphState(TypedDict):
    session_id: str
    conversation_id: str
    config_id: str
    current_node: str
    input_query: str
    extracted_variables: Dict[str, Any]
    requires_review: bool
    is_paused: bool
    system_logs: List[Dict[str, Any]]
    active_node_config: Dict[str, Any]

class ZeroTrustOrchestrator:
    """
    Zero-Trust execution compiler using LangGraph.
    Run-time evaluations hold absolute veto authority over Design-time configs.
    """
    def __init__(self, db_service: DatabaseService):
        self.db = db_service
        self.graph = self._compile_graph()

    def _compile_graph(self) -> StateGraph:
        workflow = StateGraph(GraphState)
        
        # Add abstract nodes
        workflow.add_node("data_gathering", self.data_gathering_node)
        workflow.add_node("processing", self.processing_node)
        workflow.add_node("human_intercept", self.human_intercept_node)
        workflow.add_node("action", self.action_node)

        # Set entry
        workflow.set_entry_point("data_gathering")

        # Routing rules
        workflow.add_conditional_edges(
            "data_gathering",
            self.route_data_gathering_next,
            {
                "human_intercept": "human_intercept",
                "processing": "processing"
            }
        )
        workflow.add_conditional_edges(
            "processing",
            self.route_processing_next,
            {
                "human_intercept": "human_intercept",
                "action": "action"
            }
        )
        workflow.add_edge("action", END)
        workflow.add_edge("human_intercept", END)

        return workflow.compile()

    # Node 1: Data Gathering Node
    async def data_gathering_node(self, state: GraphState) -> Dict[str, Any]:
        logs = list(state.get("system_logs", []))
        logs.append({"step": "data_gathering", "message": "Entering symptom extraction loop"})
        
        input_query = state.get("input_query", "")
        extracted = dict(state.get("extracted_variables", {}))
        
        # Simple parameter extraction logic (Single Responsibility mock)
        if "symptom" in input_query.lower() or "pain" in input_query.lower():
            extracted["symptoms"] = input_query
        
        # Conversational Guardrail: Evaluates query severity
        requires_review = state.get("requires_review", False)
        severity = self._evaluate_conversational_severity(input_query)
        
        if severity in ["RED", "YELLOW"]:
            requires_review = True
            logs.append({"step": "data_gathering", "warning": f"Conversational guardrail triggered: {severity} severity"})
            
        return {
            "extracted_variables": extracted,
            "requires_review": requires_review,
            "system_logs": logs,
            "current_node": "data_gathering"
        }

    # Node 2: Processing Node
    async def processing_node(self, state: GraphState) -> Dict[str, Any]:
        logs = list(state.get("system_logs", []))
        logs.append({"step": "processing", "message": "Analyzing clinical parameters"})
        
        extracted = state.get("extracted_variables", {})
        requires_review = state.get("requires_review", False)

        # Metric Guardrail: Verify clinical threshold parameters (e.g. vital signs, lab metrics)
        # Check if symptoms contain emergency cues or bad biometric values
        symptoms_str = str(extracted.get("symptoms", "")).lower()
        if "chest pain" in symptoms_str or "unconscious" in symptoms_str:
            requires_review = True
            logs.append({"step": "processing", "warning": "Metric guardrail threshold breached: Critical Symptoms Detected"})

        return {
            "requires_review": requires_review,
            "system_logs": logs,
            "current_node": "processing"
        }

    # Node 3: Human Intercept Node
    async def human_intercept_node(self, state: GraphState) -> Dict[str, Any]:
        logs = list(state.get("system_logs", []))
        logs.append({"step": "human_intercept", "message": "Autopilot suspended. Halting state machine for clinical audit."})
        
        # Force session status database records to flagged states
        session_id = state.get("session_id")
        conv_id = state.get("conversation_id")
        config_id = state.get("config_id")
        
        await self.db.create_or_update_session(
            session_id=UUID(session_id),
            conversation_id=UUID(conv_id),
            config_id=UUID(config_id),
            current_node="human_intercept",
            state=state,
            is_paused=True,
            requires_review=True
        )

        # Fire webhook to n8n router
        await self._trigger_n8n_escalation(session_id, "CRITICAL_GUARDRAIL_BREACH")

        return {
            "is_paused": True,
            "requires_review": True,
            "system_logs": logs,
            "current_node": "human_intercept"
        }

    # Node 4: Action Node
    async def action_node(self, state: GraphState) -> Dict[str, Any]:
        logs = list(state.get("system_logs", []))
        logs.append({"step": "action", "message": "Executing final integration actions (booking, dispatch)"})
        
        # Save session completed state
        session_id = state.get("session_id")
        conv_id = state.get("conversation_id")
        config_id = state.get("config_id")
        
        await self.db.create_or_update_session(
            session_id=UUID(session_id),
            conversation_id=UUID(conv_id),
            config_id=UUID(config_id),
            current_node="completed",
            state=state,
            is_paused=False,
            requires_review=False
        )

        return {
            "is_paused": False,
            "system_logs": logs,
            "current_node": "action"
        }

    # Edge logic routing checks
    def route_data_gathering_next(self, state: GraphState) -> str:
        # Zero-Trust Veto Override Check
        if state.get("requires_review"):
            return "human_intercept"
        
        # Check configuration limits
        node_cfg = state.get("active_node_config", {})
        if not node_cfg.get("auto_pilot", True):
            # Design-time toggle gated review requested
            return "human_intercept"
            
        return "processing"

    def route_processing_next(self, state: GraphState) -> str:
        if state.get("requires_review"):
            return "human_intercept"
        return "action"

    def _evaluate_conversational_severity(self, text: str) -> str:
        t_low = text.lower()
        if any(w in t_low for w in ["suicide", "bleeding", "severe chest pain", "choking"]):
            return "RED"
        if any(w in t_low for w in ["fever", "nausea", "migraine"]):
            return "YELLOW"
        return "GREEN"

    async def _trigger_n8n_escalation(self, session_id: str, reason: str):
        payload = {
            "session_id": session_id,
            "reason": reason,
            "severity": "RED",
            "alert_timestamp": "now"
        }
        try:
            async with httpx.AsyncClient() as client:
                await client.post(settings.N8N_ESCALATION_WEBHOOK_URL, json=payload, timeout=2.0)
        except Exception:
            # Silent fallback to allow standalone running
            pass
