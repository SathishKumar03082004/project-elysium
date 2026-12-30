"""Autonomous citizen intelligence, RL learning, and web knowledge acquisition."""

from elysium.intelligence.chat_engine import ChatEngine
from elysium.intelligence.decision_engine import CitizenDecision, DecisionEngine
from elysium.intelligence.laptop_agent import LaptopAgent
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
from elysium.intelligence.ppo import (
    PPOAgent,
    center_features,
    compute_gae,
    normalize_advantages,
    softmax,
)
from elysium.intelligence.web_learner import WebKnowledgeFetcher

__all__ = [
    "ACTIONS",
    "DOMAIN_CURRICULA",
    "ChatEngine",
    "CitizenDecision",
    "CitizenLearningModel",
    "DecisionEngine",
    "LLMClient",
    "LaptopAgent",
    "LearningSystem",
    "PPOAgent",
    "WebKnowledgeFetcher",
    "center_features",
    "classify_domain_for_topic",
    "compute_gae",
    "compute_transition_reward",
    "extract_state_features",
    "get_curriculum_summary",
    "get_domain_profile",
    "get_domain_topics",
    "get_next_unlearned_topic",
    "is_topic_in_domain",
    "normalize_advantages",
    "softmax",
]
