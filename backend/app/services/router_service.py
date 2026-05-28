from typing import Dict, Any, List, Optional, Tuple
from uuid import UUID
from backend.app.core.database import DatabaseService
from backend.app.services.embedding_service import EmbeddingService

class HRAGRouter:
    """
    Hierarchical Intent Router.
    Enforces multi-layered search routing (Semantic Filter + Logic Filter) to avoid linear lists scans.
    """
    def __init__(self, db_service: DatabaseService, embedding_service: EmbeddingService):
        self.db = db_service
        self.embeddings = embedding_service

    async def route_query(self, conversation_id: UUID, query_text: str) -> Tuple[str, Optional[Dict[str, Any]]]:
        """
        Routes incoming query.
        Returns:
            Tuple of (route_type, route_details)
            route_type can be: 'WORKFLOW_ROUTE', 'KNOWLEDGE_BYPASS'
        """
        # Layer 1: Semantic Filter (Vector similarity search)
        query_embedding = await self.embeddings.get_embedding(query_text)
        
        # Pull matching database metadata options (Cosine similarity cutoff = 0.70)
        matches = await self.db.match_knowledge_chunks(query_embedding, threshold=0.70, limit=5)
        
        if not matches:
            # Query is purely informational/non-actionable workflow, route to bypass node
            return "KNOWLEDGE_BYPASS", {"content": "General medical inquiry. Routing to simple RAG search."}

        # Collect distinct workflows from semantic matches
        candidate_workflows = []
        for m in matches:
            meta = m.get("metadata", {})
            wf_id = meta.get("workflow_id")
            if wf_id and wf_id not in candidate_workflows:
                candidate_workflows.append(wf_id)

        if not candidate_workflows:
            return "KNOWLEDGE_BYPASS", {"content": matches[0]["content"], "chunk_id": matches[0]["chunk_id"]}

        # Layer 2: Logic Filter (Evaluates candidates against historical session records)
        # Fetch patient conversation history
        session_record = await self.db.get_active_session(conversation_id)
        current_state = session_record.get("graph_state", {}) if session_record else {}

        # Evaluates candidates based on current stage context
        selected_workflow_id = self._logical_classification(query_text, candidate_workflows, current_state)
        
        return "WORKFLOW_ROUTE", {
            "workflow_id": selected_workflow_id,
            "relevant_chunks": [m["chunk_id"] for m in matches]
        }

    def _logical_classification(self, text: str, candidates: List[str], state: Dict[str, Any]) -> str:
        # Evaluate user intent against clinical state context.
        # Returns matching candidate or default path.
        if state.get("pending_lab_results") and "results" in text.lower():
            # Logic override maps to specific lab verify flow
            for c in candidates:
                if "lab" in c:
                    return c
        return candidates[0]
