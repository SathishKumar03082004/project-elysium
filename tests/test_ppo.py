import math
from datetime import datetime

from elysium.agents.citizen_factory import CitizenFactory
from elysium.agents.citizen_registry import CitizenRegistry
from elysium.intelligence import (
    CitizenLearningModel,
    DecisionEngine,
    LearningSystem,
    PPOAgent,
    center_features,
    compute_gae,
    normalize_advantages,
    softmax,
)
from elysium.memory.memory_system import MemorySystem
from elysium.simulation.activity_system import ActivitySystem
from elysium.simulation.needs_system import NeedsSystem


class _SpyLLMClient:
    def __init__(self):
        self.is_configured = True
        self.last_payload = None

    def choose_action(self, payload):
        self.last_payload = payload
        return None


def test_center_features_and_masked_softmax():
    centered = center_features([1.0, 0.0, 0.5, 1.0])
    assert centered == [1.0, -0.5, 0.0, 0.5]
    assert center_features([]) == []

    probs = softmax([100.0, 2.0, 50.0, 2.0], valid_mask=[False, True, False, True])
    assert probs[0] == 0.0
    assert probs[2] == 0.0
    assert math.isclose(probs[1], 0.5, rel_tol=1e-6)
    assert math.isclose(probs[3], 0.5, rel_tol=1e-6)
    assert math.isclose(sum(probs), 1.0, rel_tol=1e-6)


def test_compute_gae_and_normalize_advantages():
    # Two-step episode: step 0 non-terminal, step 1 terminal
    advantages, returns = compute_gae(
        rewards=[1.0, 2.0],
        values=[0.5, 1.0],
        next_values=[1.0, 99.0],  # ignored on terminal step 1
        dones=[False, True],
        gamma=0.9,
        gae_lambda=0.5,
    )
    # delta_1 = 2.0 + 0 - 1.0 = 1.0 -> adv_1 = 1.0
    # delta_0 = 1.0 + 0.9*1.0 - 0.5 = 1.4 -> adv_0 = 1.4 + 0.9*0.5*1.0 = 1.85
    assert math.isclose(advantages[1], 1.0, rel_tol=1e-6)
    assert math.isclose(advantages[0], 1.85, rel_tol=1e-6)
    assert math.isclose(returns[0], 2.35, rel_tol=1e-6)
    assert math.isclose(returns[1], 2.0, rel_tol=1e-6)

    normed = normalize_advantages([1.0, 2.0, 3.0])
    assert abs(sum(normed) / len(normed)) < 1e-6
    variance = sum(x * x for x in normed) / len(normed)
    assert abs(variance - 1.0) < 1e-4

    assert normalize_advantages([4.0]) == [4.0]
    assert normalize_advantages([2.0, 2.0]) == [0.0, 0.0]


def test_ppo_agent_updates_policy_value_and_clips_ratios():
    actions = ("idle", "eat", "work")
    agent = PPOAgent(actions=actions, n_features=3, clip_epsilon=0.2, entropy_coef=0.0)
    features = [1.0, 0.9, 0.1]

    p_before = agent.action_probs(features)["eat"]
    rollout = [
        {
            "features": features,
            "action": "eat",
            "reward": 3.0,
            "next_features": [1.0, 0.2, 0.1],
            "done": True,
            "valid_actions": list(actions),
            "old_log_prob": math.log(p_before),
            "value": agent.value(features),
        },
        {
            "features": features,
            "action": "idle",
            "reward": -2.0,
            "next_features": features,
            "done": True,
            "valid_actions": list(actions),
            "old_log_prob": math.log(agent.action_probs(features)["idle"]),
            "value": agent.value(features),
        },
    ]

    metrics = agent.update(rollout, ppo_epochs=6)
    p_after = agent.action_probs(features)["eat"]
    assert metrics["updates"] == 6
    assert p_after > p_before
    assert metrics["value_loss"] >= 0.0
    assert agent.value(features) != 0.0

    # Force ratio > 1 + clip_epsilon for positive-advantage sample (old_log_prob very negative)
    clip_agent = PPOAgent(actions=actions, n_features=3, clip_epsilon=0.2, entropy_coef=0.0)
    clip_rollout = [
        {
            "features": features,
            "action": "eat",
            "reward": 5.0,
            "next_features": features,
            "done": True,
            "valid_actions": list(actions),
            "old_log_prob": -4.0,  # ratio >> 1.2
            "value": 0.0,
        },
        {
            "features": features,
            "action": "idle",
            "reward": -5.0,
            "next_features": features,
            "done": True,
            "valid_actions": list(actions),
            "old_log_prob": -4.0,  # adv < 0, ratio >> 0.8 (not clipped on negative adv)
            "value": 0.0,
        },
    ]
    clip_metrics = clip_agent.update(clip_rollout, ppo_epochs=1)
    assert clip_metrics["clip_fraction"] > 0.0

    # Round-trip serialization
    restored = PPOAgent.from_dict(agent.to_dict(), actions, 3)
    assert restored.updates == agent.updates
    assert restored.clip_epsilon == agent.clip_epsilon
    assert restored.actor_weights == agent.actor_weights
    assert restored.critic_weights == agent.critic_weights


def test_legacy_q_model_loads_with_fresh_ppo_agent():
    legacy = {
        "citizen_id": "CIT-0001",
        "episodes": 12,
        "total_reward": 6.5,
        "epsilon": 0.15,
        "weights": {"eat": [0.1] * 9},
        "knowledge": [{"topic": "Control theory", "summary": "Feedback loops."}],
        "skills": {"engineering": 15.0},
    }
    model = CitizenLearningModel.from_dict(legacy)
    assert model.algorithm == "PPO"
    assert model.episodes == 12
    assert model.skills["engineering"] == 15.0
    assert model.knowledge[0]["topic"] == "Control theory"
    assert model.ppo is not None
    assert model.ppo.updates == 0
    assert math.isclose(sum(model.action_probs([1.0] + [0.5] * 8).values()), 1.0, rel_tol=1e-6)


def test_observe_transition_triggers_online_ppo_update():
    citizen = CitizenFactory.create_initial_population(count=1, world_time="Day 1")[0]
    learning = LearningSystem()
    model = learning.get_model(citizen.citizen_id)
    assert model.ppo is not None
    model.ppo.rollout_size = 4

    pre_time = datetime(1, 1, 1, 9, 0, 0)
    post_time = datetime(1, 1, 1, 10, 0, 0)
    pre_needs = {
        "hunger": 70.0,
        "energy": 80.0,
        "social": 20.0,
        "happiness": 60.0,
        "health": 90.0,
    }
    citizen.needs.hunger = 30.0

    for _ in range(3):
        learning.observe_transition(citizen, pre_needs, "eat", pre_time, post_time)
    assert model.ppo.updates == 0
    assert len(model.ppo.rollout_buffer) == 3

    learning.observe_transition(citizen, pre_needs, "eat", pre_time, post_time)
    assert model.ppo.updates > 0
    assert len(model.ppo.rollout_buffer) == 0


def test_train_all_runs_ppo_and_stores_memory():
    registry = CitizenRegistry(maximum_population=10)
    for c in CitizenFactory.create_initial_population(count=3, world_time="Day 1"):
        registry.register(c)

    learning = LearningSystem()
    needs = NeedsSystem()
    activities = ActivitySystem()
    memories = MemorySystem(enabled=True)

    report = learning.train_all(
        registry=registry,
        needs_system=needs,
        activity_system=activities,
        epochs=32,
        ppo_epochs=3,
        clip_epsilon=0.15,
        rollout_horizon=16,
        memory_system=memories,
        world_time=datetime(1, 1, 1, 8, 0, 0),
    )

    assert report["algorithm"] == "PPO"
    assert report["ppo_epochs"] == 3
    assert report["citizens_trained"] == 3
    for cid, stats in report["results"].items():
        assert stats["algorithm"] == "PPO"
        assert stats["ppo_updates"] >= 6
        assert stats["entropy"] >= 0.0
        assert 0.0 <= stats["clip_fraction"] <= 1.0
        assert stats["value_loss"] >= 0.0
        assert stats["approx_kl"] >= 0.0
        long_term = memories.store.get_long_term(cid)
        assert any("PPO Behavior Policy" in m.description for m in long_term)


def test_decision_engine_exposes_and_blends_ppo_policy():
    citizen = CitizenFactory.create_initial_population(count=1, world_time="Day 1")[0]
    citizen.needs.hunger = 25.0
    citizen.needs.energy = 80.0
    citizen.needs.social = 40.0
    citizen.needs.happiness = 70.0
    world_time = datetime(1, 1, 1, 18, 0, 0)

    learning = LearningSystem()
    model = learning.get_model(citizen.citizen_id)
    assert model.ppo is not None

    activities = ActivitySystem()
    spy = _SpyLLMClient()
    engine = DecisionEngine(llm_client=spy, autonomous=True, use_llm=True)

    # Untrained PPO -> ppo_policy_probs is None
    engine.decide(
        citizen,
        world_time,
        activities,
        allow_llm=True,
        learning_system=learning,
    )
    assert spy.last_payload is not None
    assert spy.last_payload["ppo_policy_probs"] is None

    # Strongly bias PPO actor toward 'walk' and increment updates
    model.ppo.actor_weights["walk"] = [4.0] + [0.0] * 8
    model.ppo.updates = 50

    decision = engine.decide(
        citizen,
        world_time,
        activities,
        allow_llm=True,
        learning_system=learning,
    )
    assert spy.last_payload["ppo_policy_probs"] is not None
    assert spy.last_payload["ppo_policy_probs"]["walk"] > 0.9
    assert decision.activity == "walk"
