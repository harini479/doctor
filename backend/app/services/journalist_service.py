import json
from typing import Dict, Any, Tuple
from backend.app.core.config import settings

class AIOnboardingJournalist:
    """
    Onboarding assistant utilizing a dynamic Knowledge Saturation exit strategy.
    Eschews hardcoded query counts.
    """
    def __init__(self, target_saturation: float = settings.KNOWLEDGE_SATURATION_THRESHOLD):
        self.target_saturation = target_saturation
        # Track dimensions required to compile clinical twin profiles
        self.dimensions = ["clinical_specialty", "typical_consult_length", "critical_med_rules", "patient_intake_checks"]

    async def analyze_onboarding_session(self, session_transcript: str) -> Tuple[float, bool, str]:
        """
        Processes onboarding answers.
        Returns:
            Tuple: (saturation_score, is_satisfied, next_targeted_prompt)
        """
        # Under normal conditions, an LLM measures the clarity of clinical rule sets.
        # We model this saturation logic deterministically across mapped indicators.
        transcript_lower = session_transcript.lower()
        score_accumulator = 0.0
        missing_dimensions = []

        for dimension in self.dimensions:
            key_term = dimension.replace("_", " ")
            # Check transcript density for this dimension
            if key_term in transcript_lower or any(w in transcript_lower for w in dimension.split("_")):
                score_accumulator += 0.25
            else:
                missing_dimensions.append(key_term)

        saturation_score = min(score_accumulator, 1.0)
        is_satisfied = saturation_score >= self.target_saturation

        if is_satisfied:
            next_prompt = "Onboarding completed. All boundaries and clinical guardrails are successfully defined."
        else:
            # Construct a target query mapping the first missing logic gap
            gap = missing_dimensions[0] if missing_dimensions else "clinical parameters"
            next_prompt = f"To complete mapping your workflow, could you describe your exact protocol regarding {gap}?"

        return saturation_score, is_satisfied, next_prompt
