"""Autonomous citizen intelligence, RL learning, and web knowledge acquisition."""

from elysium.intelligence.decision_engine import CitizenDecision, DecisionEngine
from elysium.intelligence.domain_knowledge import (
    DOMAIN_CURRICULA,
    classify_domain_for_topic,
    get_curriculum_summary,
    get_domain_profile,
    get_domain_topics,
    get_next_unlearned_topic,
    is_topic_in_domain,
)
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
    "DOMAIN_CURRICULA",
    "CitizenDecision",
    "CitizenLearningModel",
    "DecisionEngine",
    "LLMClient",
    "LearningSystem",
    "WebKnowledgeFetcher",
    "classify_domain_for_topic",
    "compute_transition_reward",
    "extract_state_features",
    "get_curriculum_summary",
    "get_domain_profile",
    "get_domain_topics",
    "get_next_unlearned_topic",
    "is_topic_in_domain",
]
