import re
import json
from typing import Dict, Tuple
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

class PIISanitizer:
    """
    Handles PII detection and redaction using deterministic regex rules.
    Adheres to Single Responsibility Principle (SRP).
    """
    def __init__(self):
        self.patterns = {
            "EMAIL": r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+",
            "PHONE": r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b",
            "SSN": r"\b\d{3}-\d{2}-\d{4}\b"
        }

    def sanitize(self, text: str) -> Tuple[str, Dict[str, str]]:
        """
        Replaces detected PII with synthetic tokens.
        Returns the sanitized text and the mapping dict for rehydration.
        """
        sanitized = text
        mapping = {}
        
        for pii_type, pattern in self.patterns.items():
            matches = re.findall(pattern, sanitized)
            for idx, match in enumerate(set(matches)):
                placeholder = f"[{pii_type}_{idx + 1}]"
                mapping[placeholder] = match
                sanitized = sanitized.replace(match, placeholder)
                
        return sanitized, mapping

    def rehydrate(self, text: str, mapping: Dict[str, str]) -> str:
        """
        Restores original values from synthetic tokens.
        """
        rehydrated = text
        for placeholder, original in mapping.items():
            rehydrated = rehydrated.replace(placeholder, original)
        return rehydrated


class PIISanitizationMiddleware(BaseHTTPMiddleware):
    """
    HTTP Middleware to intercept and sanitize request bodies.
    """
    def __init__(self, app):
        super().__init__(app)
        self.sanitizer = PIISanitizer()

    async def dispatch(self, request: Request, call_next) -> Response:
        # Only process POST / PUT methods containing patient data payloads
        if request.method in ["POST", "PUT"] and "query" in request.url.path:
            try:
                # Read and parse body
                body_bytes = await request.body()
                body_str = body_bytes.decode("utf-8")
                
                body_json = json.loads(body_str)
                if "query_text" in body_json:
                    sanitized_text, mapping = self.sanitizer.sanitize(body_json["query_text"])
                    body_json["query_text"] = sanitized_text
                    
                    # Store mapping in request state for response rehydration
                    request.state.pii_mapping = mapping
                    
                    # Reconstruct modified body
                    new_body = json.dumps(body_json).encode("utf-8")
                    
                    # Mocking request receive stream to inject sanitized payload
                    async def receive():
                        return {"type": "http.request", "body": new_body, "more_body": False}
                    
                    request._receive = receive
            except Exception:
                # Fall back to unmodified request if body parsing fails
                pass

        response = await call_next(request)
        return response
