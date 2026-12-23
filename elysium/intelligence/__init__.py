"""Autonomous citizen intelligence, RL learning, and web knowledge acquisition."""

from elysium.intelligence.decision_engine import CitizenDecision, DecisionEngine
from elysium.intelligence.learning import (
    ACTIONS,
    CitizenLearningModel,
    LearningSystem,
    compute_transition_reward,
    extract_state_features,
)
from elysium.intelligence.llm_client import LLMClient
from elysium.intelligence.web_learner import WebKnowledgeFetcher

__all__ = [
    "ACTIONS",
    "CitizenDecision",
    "CitizenLearningModel",
    "DecisionEngine",
    "LLMClient",
    "LearningSystem",
    "WebKnowledgeFetcher",
    "compute_transition_reward",
    "extract_state_features",
]
