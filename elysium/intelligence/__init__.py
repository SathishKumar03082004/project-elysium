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
from elysium.intelligence.master_agent import MasterOrchestrator, is_safe_pc_path
from elysium.intelligence.nexus_memory import NexusMemoryStore
from elysium.intelligence.project_workspace import ProjectWorkspaceManager
from elysium.intelligence.role_agent import (
    ROLE_PLAYBOOKS,
    build_team_roster,
    generate_role_deliverable,
    get_role_profile,
    is_role_dev_task,
)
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
    "MasterOrchestrator",
    "NexusMemoryStore",
    "ProjectWorkspaceManager",
    "PPOAgent",
    "ROLE_PLAYBOOKS",
    "WebKnowledgeFetcher",
    "build_team_roster",
    "center_features",
    "classify_domain_for_topic",
    "compute_gae",
    "compute_transition_reward",
    "extract_state_features",
    "generate_role_deliverable",
    "get_curriculum_summary",
    "get_domain_profile",
    "get_domain_topics",
    "get_next_unlearned_topic",
    "get_role_profile",
    "is_role_dev_task",
    "is_safe_pc_path",
    "is_topic_in_domain",
    "normalize_advantages",
    "softmax",
]
