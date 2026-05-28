from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from uuid import UUID
from supabase import create_client, Client
from backend.app.core.config import settings

class DatabaseService(ABC):
    @abstractmethod
    async def get_active_session(self, session_id: UUID) -> Optional[Dict[str, Any]]:
        pass

    @abstractmethod
    async def create_or_update_session(self, session_id: UUID, conversation_id: UUID, config_id: UUID, current_node: str, state: Dict[str, Any], is_paused: bool, requires_review: bool) -> Dict[str, Any]:
        pass

    @abstractmethod
    async def match_knowledge_chunks(self, embedding: List[float], threshold: float, limit: int) -> List[Dict[str, Any]]:
        pass

    @abstractmethod
    async def create_audit_log(self, session_id: UUID, step_name: str, prompt: str, response: str, chunk_ids: List[UUID], score: float) -> Dict[str, Any]:
        pass

    @abstractmethod
    async def get_expert_config(self, config_id: UUID) -> Optional[Dict[str, Any]]:
        pass


class SupabaseDatabaseService(DatabaseService):
    def __init__(self):
        # In a real environment, this client connects to Supabase URL and Key.
        # We handle failures gracefully for mock running.
        try:
            self.client: Client = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)
        except Exception:
            self.client = None

    async def get_active_session(self, session_id: UUID) -> Optional[Dict[str, Any]]:
        if not self.client:
            return {"session_id": str(session_id), "graph_state": {}, "is_paused": False, "requires_review": False}
        
        response = self.client.table("active_sessions").select("*").eq("session_id", str(session_id)).execute()
        return response.data[0] if response.data else None

    async def create_or_update_session(
        self, session_id: UUID, conversation_id: UUID, config_id: UUID, current_node: str, state: Dict[str, Any], is_paused: bool, requires_review: bool
    ) -> Dict[str, Any]:
        payload = {
            "session_id": str(session_id),
            "conversation_id": str(conversation_id),
            "config_id": str(config_id),
            "current_node": current_node,
            "graph_state": state,
            "is_paused": is_paused,
            "requires_review": requires_review,
            "updated_at": "now()"
        }
        if not self.client:
            return payload

        # Upsert operation to save active session state
        response = self.client.table("active_sessions").upsert(payload).execute()
        return response.data[0] if response.data else payload

    async def match_knowledge_chunks(self, embedding: List[float], threshold: float, limit: int) -> List[Dict[str, Any]]:
        if not self.client:
            # Fallback mock response for testing environment
            return [
                {
                    "chunk_id": "00000000-0000-0000-0000-000000000001",
                    "content": "Clinical Standard Operating Procedure for Cardiac Chest Pain symptoms evaluation.",
                    "order_index": 1,
                    "metadata": {"workflow_id": "11111111-1111-1111-1111-111111111111"}
                }
            ]
        
        response = self.client.rpc("match_knowledge_chunks", {
            "query_embedding": embedding,
            "match_threshold": threshold,
            "match_count": limit
        }).execute()
        return response.data

    async def create_audit_log(
        self, session_id: UUID, step_name: str, prompt: str, response: str, chunk_ids: List[UUID], score: float
    ) -> Dict[str, Any]:
        payload = {
            "session_id": str(session_id),
            "step_name": step_name,
            "prompt_used": prompt,
            "response_generated": response,
            "retrieved_chunk_ids": [str(cid) for cid in chunk_ids],
            "classification_score": score
        }
        if not self.client:
            return payload

        res = self.client.table("glass_box_audit_logs").insert(payload).execute()
        return res.data[0] if res.data else payload

    async def get_expert_config(self, config_id: UUID) -> Optional[Dict[str, Any]]:
        if not self.client:
            # Default configuration for execution verification
            return {
                "config_id": str(config_id),
                "doctor_id": "22222222-2222-2222-2222-222222222222",
                "workflow_config": {
                    "template_id": "33333333-3333-3333-3333-333333333333",
                    "version": "1.0.0",
                    "nodes": [
                        {"node_name": "data_gathering", "auto_pilot": True, "required_variables": ["symptoms", "duration"], "linked_knowledge_indexes": [1]},
                        {"node_name": "processing", "auto_pilot": True, "required_variables": ["symptoms"], "linked_knowledge_indexes": [2]}
                    ]
                }
            }
        
        response = self.client.table("expert_twin_configs").select("*").eq("config_id", str(config_id)).execute()
        return response.data[0] if response.data else None
