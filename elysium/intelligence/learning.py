"""Online reinforcement learning (contextual Q-learning) and internet knowledge learning for citizens."""

from __future__ import annotations

import json
import math
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from elysium.intelligence.domain_knowledge import (
    DOMAIN_CURRICULA,
    build_default_first_topics,
    classify_domain_for_topic,
    get_curriculum_summary,
    get_domain_profile,
    get_domain_topics,
    get_next_unlearned_topic,
    is_topic_in_domain,
)
from elysium.intelligence.ppo import PPOAgent


ACTIONS = ("idle", "sleep", "eat", "work", "socialize", "walk")
FEATURE_NAMES = (
    "bias",
    "hunger",
    "energy_deficit",
    "social_need",
    "happiness",
    "health",
    "is_workday",
    "is_night",
    "crowd_density",
)


def extract_state_features(
    citizen: Any,
    world_time: datetime,
    crowd_density: float = 0.0,
) -> list[float]:
    """Convert citizen needs and world time into a normalized 9-element feature vector."""
    needs = citizen.needs
    hour = world_time.hour
    is_workday = 1.0 if 8 <= hour < 17 else 0.0
    is_night = 1.0 if (hour >= 22 or hour < 6) else 0.0
    return [
        1.0,
        needs.hunger / 100.0,
        (100.0 - needs.energy) / 100.0,
        needs.social / 100.0,
        needs.happiness / 100.0,
        needs.health / 100.0,
        is_workday,
        is_night,
        max(0.0, min(1.0, crowd_density)),
    ]


def compute_transition_reward(
    pre_needs: dict[str, float],
    activity: str,
    citizen: Any,
    world_time: datetime,
) -> float:
    """Compute a bounded reinforcement reward signal from need & life-state deltas."""
    post = citizen.needs
    hunger_relief = (pre_needs["hunger"] - post.hunger) * 0.055
    energy_gain = (post.energy - pre_needs["energy"]) * 0.045
    social_relief = (pre_needs["social"] - post.social) * 0.02
    happiness_delta = (post.happiness - pre_needs["happiness"]) * 0.08
    health_delta = (post.health - pre_needs["health"]) * 0.25

    reward = hunger_relief + energy_gain + social_relief + happiness_delta + health_delta

    hour = world_time.hour
    healthy_workday = (
        8 <= hour < 17
        and pre_needs["energy"] > 35
        and pre_needs["hunger"] < 65
        and pre_needs["social"] < 70
    )
    if activity == "work" and healthy_workday:
        reward += 2.6 + 0.9 * (citizen.personality.discipline / 100.0)
    elif healthy_workday and activity != "work":
        # Opportunity cost for idling/unneeded recovery during a healthy workday
        reward -= 1.0
    if activity == "sleep" and (hour >= 22 or hour < 6) and pre_needs["energy"] < 85:
        reward += 0.9
    if activity == "eat" and pre_needs["hunger"] >= 50:
        reward += 0.9
    if activity == "socialize" and pre_needs["social"] >= 45:
        reward += 0.8 + 0.6 * (citizen.personality.sociability / 100.0)
    if activity == "walk" and pre_needs["happiness"] < 80:
        reward += 0.45 * (citizen.personality.curiosity / 100.0)

    # Penalize neglecting urgent physiological needs or doing unneeded recovery
    if pre_needs["hunger"] >= 65 and activity != "eat":
        reward -= 1.8
    if pre_needs["energy"] <= 30 and activity != "sleep":
        reward -= 1.8
    if pre_needs["social"] >= 70 and activity != "socialize" and pre_needs["hunger"] < 65 and pre_needs["energy"] > 30:
        reward -= 1.0
    if activity == "eat" and pre_needs["hunger"] < 40:
        reward -= 1.5
    if activity == "sleep" and pre_needs["energy"] > 65 and not (hour >= 22 or hour < 6):
        reward -= 1.4
    if activity == "socialize" and pre_needs["social"] < 40:
        reward -= 1.1

    if citizen.status != "alive":
        reward -= 5.0
    elif citizen.life_state == "critical":
        reward -= 1.0

    return max(-5.0, min(5.0, reward))


@dataclass
class CitizenLearningModel:
    """Per-citizen PPO actor-critic policy (+ legacy Q-weights), stats, and learned knowledge."""

    citizen_id: str
    weights: dict[str, list[float]] = field(default_factory=dict)
    episodes: int = 0
    total_reward: float = 0.0
    learning_rate: float = 0.08
    discount: float = 0.9
    epsilon: float = 0.25
    knowledge: list[dict[str, Any]] = field(default_factory=list)
    skills: dict[str, float] = field(default_factory=dict)
    action_counts: dict[str, int] = field(default_factory=dict)
    algorithm: str = "PPO"
    ppo: PPOAgent | None = None

    def __post_init__(self) -> None:
        n_features = len(FEATURE_NAMES)
        for action in ACTIONS:
            if action not in self.weights or len(self.weights[action]) != n_features:
                self.weights[action] = [0.0] * n_features
            self.action_counts.setdefault(action, 0)
        if self.ppo is None:
            self.ppo = PPOAgent(actions=ACTIONS, n_features=n_features)

    @property
    def avg_reward(self) -> float:
        return round(self.total_reward / self.episodes, 3) if self.episodes > 0 else 0.0

    def q_value(self, features: list[float], action: str) -> float:
        w = self.weights.get(action)
        if not w:
            return 0.0
        return sum(wi * xi for wi, xi in zip(w, features))

    def predict_scores(self, features: list[float]) -> dict[str, float]:
        return {action: self.q_value(features, action) for action in ACTIONS}

    def update(
        self,
        features: list[float],
        action: str,
        reward: float,
        next_features: list[float],
        valid_next_actions: list[str] | None = None,
    ) -> float:
        """Apply one TD(0) linear Q-learning update step and return TD error."""
        if action not in self.weights:
            return 0.0

        current_q = self.q_value(features, action)
        next_candidates = valid_next_actions or list(ACTIONS)
        max_next_q = max(self.q_value(next_features, a) for a in next_candidates)
        td_target = reward + self.discount * max_next_q
        td_error = td_target - current_q

        w = self.weights[action]
        for i, xi in enumerate(features):
            w[i] = max(-4.0, min(4.0, w[i] + self.learning_rate * td_error * xi))

        self.episodes += 1
        self.total_reward += reward
        self.action_counts[action] = self.action_counts.get(action, 0) + 1
        self.epsilon = max(0.05, self.epsilon * 0.995)
        return td_error

    def select_ucb_action(
        self,
        features: list[float],
        valid_actions: list[str],
        c: float = 0.65,
    ) -> str:
        """Select action using Q-value + Upper Confidence Bound (UCB) exploration bonus."""
        total_n = max(1, sum(self.action_counts.get(a, 0) for a in valid_actions))
        best_action = valid_actions[0]
        best_score = -1e9
        for a in valid_actions:
            n_a = self.action_counts.get(a, 0)
            bonus = c * math.sqrt(math.log(total_n + 1.0) / (n_a + 1.0))
            score = self.q_value(features, a) + bonus
            if score > best_score:
                best_score = score
                best_action = a
        return best_action

    def learned_insights(self) -> list[str]:
        """Distill learned Q-weights into human-readable policy takeaways."""
        probes = [
            ("when hungry", [1.0, 0.85, 0.2, 0.2, 0.6, 0.9, 1.0, 0.0, 0.2]),
            ("when tired", [1.0, 0.2, 0.85, 0.2, 0.6, 0.9, 0.0, 1.0, 0.1]),
            ("when lonely", [1.0, 0.2, 0.2, 0.85, 0.5, 0.9, 0.0, 0.0, 0.8]),
            ("during daytime", [1.0, 0.2, 0.15, 0.2, 0.8, 0.95, 1.0, 0.0, 0.3]),
        ]
        return [f"{self.top_action(vec)} {label}" for label, vec in probes]

    def add_knowledge(
        self,
        item: dict[str, Any],
        max_items: int = 50,
        skill_gain: float = 5.0,
    ) -> None:
        topic = item.get("topic", "").strip().lower()
        self.knowledge = [k for k in self.knowledge if k.get("topic", "").strip().lower() != topic]
        self.knowledge.insert(0, item)
        self.knowledge = self.knowledge[:max_items]

        skill = item.get("skill")
        if skill:
            self.skills[skill] = round(min(100.0, self.skills.get(skill, 0.0) + skill_gain), 1)

    def learned_topic_names(self) -> set[str]:
        names: set[str] = set()
        for k in self.knowledge:
            if k.get("topic"):
                names.add(k["topic"].strip().lower())
            if k.get("curriculum_topic"):
                names.add(k["curriculum_topic"].strip().lower())
        return names

    def domain_progress(self, occupation: str) -> dict[str, Any]:
        """Compute domain mastery metrics and remaining curriculum topics for an occupation."""
        profile = get_domain_profile(occupation)
        all_topics = get_domain_topics(occupation)
        known = self.learned_topic_names()

        learned_domain = [t for t in all_topics if t.lower() in known]
        unlearned_domain = [t for t in all_topics if t.lower() not in known]
        total = len(all_topics)
        pct = round((len(learned_domain) / total) * 100.0, 1) if total > 0 else 100.0

        return {
            "domain": profile["domain"],
            "skill": profile["skill"],
            "skill_level": self.skills.get(profile["skill"], 0.0),
            "study_locations": list(profile.get("study_locations", [])),
            "learned_count": len(learned_domain),
            "total_topics": total,
            "mastery_pct": pct,
            "next_topic": unlearned_domain[0] if unlearned_domain else None,
            "learned_topics": learned_domain,
            "unlearned_topics": unlearned_domain,
            "all_topics": all_topics,
        }

    def action_probs(
        self,
        features: list[float],
        valid_actions: list[str] | None = None,
    ) -> dict[str, float]:
        """Return the citizen's PPO policy probability distribution over actions."""
        assert self.ppo is not None
        return self.ppo.action_probs(features, valid_actions=valid_actions)

    def top_action(self, features: list[float]) -> str:
        if self.ppo is not None and self.ppo.updates > 0:
            probs = self.ppo.action_probs(features)
            return max(probs.items(), key=lambda pair: pair[1])[0]
        scores = self.predict_scores(features)
        return max(scores.items(), key=lambda pair: pair[1])[0]

    def summary(self, occupation: str | None = None) -> dict[str, Any]:
        assert self.ppo is not None
        data: dict[str, Any] = {
            "algorithm": self.algorithm,
            "episodes": self.episodes,
            "avg_reward": self.avg_reward,
            "epsilon": round(self.epsilon, 3),
            "skills": dict(self.skills),
            "insights": self.learned_insights(),
            "action_counts": dict(self.action_counts),
            "ppo": self.ppo.metrics(),
            "knowledge_count": len(self.knowledge),
            "knowledge": self.knowledge[:12],
        }
        if occupation:
            data["domain_progress"] = self.domain_progress(occupation)
        return data

    def to_dict(self) -> dict[str, Any]:
        return {
            "citizen_id": self.citizen_id,
            "algorithm": self.algorithm,
            "weights": self.weights,
            "episodes": self.episodes,
            "total_reward": self.total_reward,
            "learning_rate": self.learning_rate,
            "discount": self.discount,
            "epsilon": self.epsilon,
            "knowledge": self.knowledge,
            "skills": self.skills,
            "action_counts": self.action_counts,
            "ppo": self.ppo.to_dict() if self.ppo is not None else None,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CitizenLearningModel:
        ppo_data = data.get("ppo")
        ppo = (
            PPOAgent.from_dict(ppo_data, ACTIONS, len(FEATURE_NAMES))
            if isinstance(ppo_data, dict)
            else PPOAgent(actions=ACTIONS, n_features=len(FEATURE_NAMES))
        )
        return cls(
            citizen_id=data["citizen_id"],
            weights=data.get("weights", {}),
            episodes=int(data.get("episodes", 0)),
            total_reward=float(data.get("total_reward", 0.0)),
            learning_rate=float(data.get("learning_rate", 0.08)),
            discount=float(data.get("discount", 0.9)),
            epsilon=float(data.get("epsilon", 0.25)),
            knowledge=list(data.get("knowledge", [])),
            skills=dict(data.get("skills", {})),
            action_counts=dict(data.get("action_counts", {})),
            algorithm=str(data.get("algorithm", "PPO")),
            ppo=ppo,
        )


class LearningSystem:
    """Coordinates online Q-learning, batch replay training, domain curricula, and web learning."""

    OCCUPATION_TOPICS = build_default_first_topics()
    DOMAIN_CURRICULA = DOMAIN_CURRICULA

    def __init__(self, web_fetcher: Any | None = None) -> None:
        self.models: dict[str, CitizenLearningModel] = {}
        self.replay_buffer: list[dict[str, Any]] = []
        self.web_fetcher = web_fetcher
        self._last_auto_study: dict[str, datetime] = {}

    def get_model(self, citizen_id: str) -> CitizenLearningModel:
        if citizen_id not in self.models:
            self.models[citizen_id] = CitizenLearningModel(citizen_id=citizen_id)
        return self.models[citizen_id]

    def observe_transition(
        self,
        citizen: Any,
        pre_needs: dict[str, float],
        activity: str,
        pre_time: datetime,
        post_time: datetime,
        crowd_density: float = 0.0,
        valid_next_actions: list[str] | None = None,
    ) -> float:
        """Observe a completed simulation segment and update the citizen's Q-model."""
        model = self.get_model(citizen.citizen_id)
        # Reconstruct pre-state features cleanly
        saved_needs = (
            citizen.needs.hunger,
            citizen.needs.energy,
            citizen.needs.social,
            citizen.needs.happiness,
            citizen.needs.health,
        )
        post_features = extract_state_features(citizen, post_time, crowd_density=crowd_density)
        reward = compute_transition_reward(pre_needs, activity, citizen, pre_time)

        citizen.needs.hunger = pre_needs["hunger"]
        citizen.needs.energy = pre_needs["energy"]
        citizen.needs.social = pre_needs["social"]
        citizen.needs.happiness = pre_needs["happiness"]
        citizen.needs.health = pre_needs["health"]
        pre_features = extract_state_features(citizen, pre_time, crowd_density=crowd_density)

        (
            citizen.needs.hunger,
            citizen.needs.energy,
            citizen.needs.social,
            citizen.needs.happiness,
            citizen.needs.health,
        ) = saved_needs

        model.update(
            pre_features,
            activity,
            reward,
            post_features,
            valid_next_actions=valid_next_actions,
        )
        # Buffer real transition for online PPO-Clip actor-critic updates
        if model.ppo is not None:
            model.ppo.store_transition(
                features=pre_features,
                action=activity,
                reward=reward,
                next_features=post_features,
                done=(citizen.status != "alive"),
                valid_actions=valid_next_actions,
                auto_update=True,
            )
        self.replay_buffer.append({
            "citizen_id": citizen.citizen_id,
            "features": pre_features,
            "action": activity,
            "reward": reward,
            "next_features": post_features,
        })
        self.replay_buffer = self.replay_buffer[-500:]
        return reward

    def train_all(
        self,
        registry: Any,
        needs_system: Any,
        activity_system: Any,
        epochs: int = 40,
        seed: int = 42,
        memory_system: Any | None = None,
        world_time: datetime | str | None = None,
        ppo_epochs: int = 4,
        clip_epsilon: float | None = None,
        rollout_horizon: int = 16,
    ) -> dict[str, Any]:
        """Train every citizen's PPO actor-critic policy with GAE-lambda and clipped objective."""
        from copy import deepcopy

        rng = random.Random(seed)
        results: dict[str, dict[str, Any]] = {}
        trajectory_len = 4

        for citizen in registry.get_all():
            model = self.get_model(citizen.citizen_id)
            assert model.ppo is not None
            if clip_epsilon is not None:
                model.ppo.clip_epsilon = float(clip_epsilon)

            sim_citizen = deepcopy(citizen)
            sim_citizen.status = "alive"
            rollout: list[dict[str, Any]] = []
            sim_time = datetime(1, 1, 1, 8, 0, 0)
            crowd = 0.4

            for step_idx in range(epochs):
                is_reset = (step_idx % trajectory_len == 0)
                if is_reset:
                    # Cycle through balanced, hungry, tired, lonely, night, and random scenarios
                    scenario = (step_idx // trajectory_len) % 6
                    if scenario == 0:  # Hungry (across day and evening to avoid spurious workday bias)
                        sim_citizen.needs.hunger = rng.uniform(68.0, 92.0)
                        sim_citizen.needs.energy = rng.uniform(50.0, 95.0)
                        sim_citizen.needs.social = rng.uniform(10.0, 45.0)
                        hour = rng.choice([7, 12, 18, 20])
                    elif scenario == 1:  # Exhausted / tired
                        sim_citizen.needs.hunger = rng.uniform(10.0, 45.0)
                        sim_citizen.needs.energy = rng.uniform(8.0, 28.0)
                        sim_citizen.needs.social = rng.uniform(10.0, 45.0)
                        hour = rng.choice([22, 23, 0, 1, 2])
                    elif scenario == 2:  # Lonely / social evening
                        sim_citizen.needs.hunger = rng.uniform(10.0, 45.0)
                        sim_citizen.needs.energy = rng.uniform(50.0, 95.0)
                        sim_citizen.needs.social = rng.uniform(70.0, 95.0)
                        hour = rng.randint(17, 21)
                    elif scenario == 3:  # Balanced productive workday
                        sim_citizen.needs.hunger = rng.uniform(5.0, 35.0)
                        sim_citizen.needs.energy = rng.uniform(60.0, 100.0)
                        sim_citizen.needs.social = rng.uniform(5.0, 35.0)
                        hour = rng.randint(8, 16)
                    elif scenario == 4:  # Nighttime recovery
                        sim_citizen.needs.hunger = rng.uniform(10.0, 50.0)
                        sim_citizen.needs.energy = rng.uniform(25.0, 75.0)
                        sim_citizen.needs.social = rng.uniform(10.0, 50.0)
                        hour = rng.choice([22, 23, 0, 1, 2, 3, 4])
                    else:  # Mixed exploratory state
                        sim_citizen.needs.hunger = rng.uniform(5.0, 90.0)
                        sim_citizen.needs.energy = rng.uniform(10.0, 100.0)
                        sim_citizen.needs.social = rng.uniform(5.0, 90.0)
                        hour = rng.randint(0, 23)

                    sim_citizen.needs.happiness = rng.uniform(35.0, 95.0)
                    sim_citizen.needs.health = rng.uniform(65.0, 100.0)
                    sim_citizen.needs.comfort = rng.uniform(45.0, 100.0)
                    sim_time = datetime(1, 1, 1, hour, 0, 0)
                    crowd = rng.uniform(0.1, 0.9)

                features = extract_state_features(sim_citizen, sim_time, crowd_density=crowd)
                valid_actions = [a for a in ACTIONS if activity_system.can_perform(sim_citizen, a)]
                if not valid_actions:
                    valid_actions = ["idle"]

                action, old_log_p, value = model.ppo.select_action(
                    features,
                    valid_actions=valid_actions,
                    rng=rng,
                )

                pre_needs = {
                    "hunger": sim_citizen.needs.hunger,
                    "energy": sim_citizen.needs.energy,
                    "social": sim_citizen.needs.social,
                    "happiness": sim_citizen.needs.happiness,
                    "health": sim_citizen.needs.health,
                }
                duration = 0.5 if action in {"eat", "walk"} else 1.5
                needs_system.apply_activity(sim_citizen, action, duration)
                died = sim_citizen.status != "alive"
                if died:
                    sim_citizen.status = "alive"
                    sim_citizen.needs.health = 70.0

                next_time = sim_time + timedelta(hours=duration)
                next_features = extract_state_features(sim_citizen, next_time, crowd_density=crowd)
                reward = compute_transition_reward(pre_needs, action, sim_citizen, sim_time)
                done = died or ((step_idx + 1) % trajectory_len == 0)

                rollout.append({
                    "features": features,
                    "action": action,
                    "reward": reward,
                    "next_features": next_features,
                    "done": done,
                    "valid_actions": valid_actions,
                    "old_log_prob": old_log_p,
                    "value": value,
                })

                # Keep legacy linear Q-weights & stats synced on the same step
                next_valid = [a for a in ACTIONS if activity_system.can_perform(sim_citizen, a)] or ["idle"]
                model.update(features, action, reward, next_features, valid_next_actions=next_valid)

                sim_time = next_time

                # Run PPO-Clip update once a full rollout batch is collected
                if len(rollout) >= max(4, rollout_horizon):
                    model.ppo.update(rollout, ppo_epochs=ppo_epochs, rng=rng)
                    rollout = []

            # Flush any remaining transitions in the current rollout (or pending online buffer >= 4)
            if rollout:
                model.ppo.update(rollout, ppo_epochs=ppo_epochs, rng=rng)
            elif len(model.ppo.rollout_buffer) >= 4:
                model.ppo.update_from_buffer(ppo_epochs=ppo_epochs, rng=rng)

            ppo_metrics = model.ppo.metrics()
            insights = model.learned_insights()
            if memory_system is not None:
                memory_system.record_learned_memory(
                    citizen=citizen,
                    topic="PPO Behavior Policy",
                    summary=(
                        f"PPO trained {epochs} steps ({ppo_metrics['updates']} updates, "
                        f"avg reward {model.avg_reward:+.2f}, entropy {ppo_metrics['entropy']:.2f}, "
                        f"clip frac {ppo_metrics['clip_fraction']:.2f}): "
                        f"{', '.join(insights[:3])}."
                    ),
                    world_time=world_time or "0001-01-01T08:00:00",
                    source="ppo-training",
                    importance=8,
                    tags=["ppo", "rl", "policy", "training"],
                )

            day_probe = extract_state_features(citizen, datetime(1, 1, 1, 11, 0), crowd_density=0.4)
            results[citizen.citizen_id] = {
                "name": citizen.name,
                "algorithm": "PPO",
                "episodes": model.episodes,
                "avg_reward": model.avg_reward,
                "epsilon": round(model.epsilon, 3),
                "ppo_updates": ppo_metrics["updates"],
                "entropy": ppo_metrics["entropy"],
                "clip_fraction": ppo_metrics["clip_fraction"],
                "value_loss": ppo_metrics["value_loss"],
                "approx_kl": ppo_metrics["approx_kl"],
                "top_day_action": model.top_action(day_probe),
                "insights": insights,
            }

        return {
            "algorithm": "PPO",
            "epochs": epochs,
            "ppo_epochs": ppo_epochs,
            "citizens_trained": len(results),
            "results": results,
        }

    def default_topic_for(self, citizen: Any) -> tuple[str, str]:
        """Return the next unlearned domain topic and skill key for a citizen."""
        model = self.get_model(citizen.citizen_id)
        profile = get_domain_profile(citizen.occupation)
        next_topic = get_next_unlearned_topic(
            citizen.occupation,
            model.learned_topic_names(),
        )
        if next_topic is None:
            next_topic = profile["topics"][0][0]
        return next_topic, profile["skill"]

    def get_domain_curriculum(self, citizen: Any) -> dict[str, Any]:
        """Return full domain mastery status and remaining topics for a citizen."""
        return self.get_model(citizen.citizen_id).domain_progress(citizen.occupation)

    def learn_from_internet(
        self,
        citizen: Any,
        topic: str | None = None,
        world_time: datetime | str | None = None,
        memory_system: Any | None = None,
        llm_client: Any | None = None,
        allow_curriculum_fallback: bool = False,
        allow_web: bool = True,
    ) -> dict[str, Any]:
        """Fetch live knowledge (or domain curriculum fallback) and store it permanently in AI memory."""
        default_topic, _ = self.default_topic_for(citizen)
        chosen_topic = (topic or "").strip() or default_topic

        domain_name, skill, in_domain = classify_domain_for_topic(
            chosen_topic,
            preferred_occupation=citizen.occupation,
        )

        article: dict[str, Any] | None = None
        if allow_web:
            if self.web_fetcher is None:
                from elysium.intelligence.web_learner import WebKnowledgeFetcher

                self.web_fetcher = WebKnowledgeFetcher()
            try:
                article = self.web_fetcher.fetch_topic(chosen_topic)
            except ConnectionError:
                if not allow_curriculum_fallback:
                    raise

        if article is None:
            fallback = get_curriculum_summary(citizen.occupation, chosen_topic)
            if fallback is None:
                raise ConnectionError(
                    f"Could not fetch internet knowledge for '{chosen_topic}' "
                    "and no built-in curriculum summary exists for it."
                )
            article = {
                "title": chosen_topic,
                "summary": fallback,
                "url": "",
                "source": "domain-curriculum",
            }

        # Re-classify on the resolved canonical article title
        domain_name, skill, in_domain = classify_domain_for_topic(
            article["title"],
            preferred_occupation=citizen.occupation,
        )
        insight = self._distill_insight(citizen, article, llm_client=llm_client)

        ts = (
            world_time.isoformat(timespec="seconds")
            if isinstance(world_time, datetime)
            else str(world_time or "0001-01-01T08:00:00")
        )

        knowledge_item = {
            "topic": article["title"],
            "curriculum_topic": chosen_topic if is_topic_in_domain(chosen_topic, citizen.occupation) else None,
            "summary": insight,
            "full_content": str(article.get("full_content", "") or article.get("summary", ""))[:2200],
            "key_points": list(article.get("key_points", []))[:6],
            "source_url": article.get("url", ""),
            "source": article.get("source", "web"),
            "sources": list(article.get("sources", []))[:4],
            "domain": domain_name,
            "skill": skill,
            "in_domain": in_domain,
            "learned_at": ts,
        }

        model = self.get_model(citizen.citizen_id)
        skill_gain = 5.0 if in_domain else 2.5
        model.add_knowledge(knowledge_item, skill_gain=skill_gain)

        # Bigger happiness boost & memory importance for domain mastery
        citizen.needs.happiness = min(100.0, citizen.needs.happiness + (4.0 if in_domain else 2.5))
        citizen.current_thought = f"Learned {article['title']} ({domain_name}): {insight[:78]}"[:140]
        citizen.current_goal = f"Apply {article['title'][:28]} knowledge"

        if memory_system is not None:
            tags = [skill, domain_name.lower()]
            if in_domain:
                tags.append("domain")
            memory_system.record_learned_memory(
                citizen=citizen,
                topic=article["title"],
                summary=insight,
                world_time=world_time or ts,
                source=article.get("source", "internet"),
                importance=9 if in_domain else 8,
                tags=tags,
            )

        return knowledge_item

    def learn_domain_curriculum(
        self,
        citizen: Any,
        count: int | None = None,
        world_time: datetime | str | None = None,
        memory_system: Any | None = None,
        llm_client: Any | None = None,
        allow_curriculum_fallback: bool = True,
        allow_web: bool = True,
    ) -> list[dict[str, Any]]:
        """Teach a citizen the next `count` (or all remaining) unlearned topics in their domain."""
        model = self.get_model(citizen.citizen_id)
        progress = model.domain_progress(citizen.occupation)
        targets = progress["unlearned_topics"]
        if count is not None:
            if count <= 0:
                return []
            targets = targets[:count]

        learned: list[dict[str, Any]] = []
        for topic in targets:
            try:
                item = self.learn_from_internet(
                    citizen=citizen,
                    topic=topic,
                    world_time=world_time,
                    memory_system=memory_system,
                    llm_client=llm_client,
                    allow_curriculum_fallback=allow_curriculum_fallback,
                    allow_web=allow_web,
                )
                learned.append(item)
            except ConnectionError:
                continue
        return learned

    def learn_all_domains(
        self,
        registry: Any,
        count_per_citizen: int | None = None,
        world_time: datetime | str | None = None,
        memory_system: Any | None = None,
        llm_client: Any | None = None,
        allow_curriculum_fallback: bool = True,
        allow_web: bool = True,
    ) -> dict[str, Any]:
        """Teach every alive citizen their domain-specific curriculum topics."""
        by_citizen: dict[str, list[dict[str, Any]]] = {}
        total_learned = 0
        for citizen in registry.get_all():
            if citizen.status != "alive":
                continue
            items = self.learn_domain_curriculum(
                citizen=citizen,
                count=count_per_citizen,
                world_time=world_time,
                memory_system=memory_system,
                llm_client=llm_client,
                allow_curriculum_fallback=allow_curriculum_fallback,
                allow_web=allow_web,
            )
            by_citizen[citizen.citizen_id] = items
            total_learned += len(items)
        return {
            "citizens_processed": len(by_citizen),
            "topics_learned": total_learned,
            "by_citizen": by_citizen,
        }

    def auto_study_step(
        self,
        citizen: Any,
        location: str,
        world_time: datetime,
        memory_system: Any | None = None,
        llm_client: Any | None = None,
        allow_web: bool = False,
        cooldown_hours: float = 6.0,
    ) -> dict[str, Any] | None:
        """Autonomously learn the next domain topic when studying at a domain location."""
        profile = get_domain_profile(citizen.occupation)
        if location not in profile.get("study_locations", []):
            return None

        last_time = self._last_auto_study.get(citizen.citizen_id)
        if last_time is not None:
            elapsed_h = (world_time - last_time).total_seconds() / 3600.0
            if elapsed_h < cooldown_hours:
                return None

        model = self.get_model(citizen.citizen_id)
        next_topic = get_next_unlearned_topic(
            citizen.occupation,
            model.learned_topic_names(),
        )
        if next_topic is None:
            return None

        self._last_auto_study[citizen.citizen_id] = world_time
        return self.learn_from_internet(
            citizen=citizen,
            topic=next_topic,
            world_time=world_time,
            memory_system=memory_system,
            llm_client=llm_client,
            allow_curriculum_fallback=True,
            allow_web=allow_web,
        )

    def share_knowledge(
        self,
        teacher: Any,
        student: Any,
        world_time: datetime | str,
        memory_system: Any | None = None,
    ) -> dict[str, Any] | None:
        """Transfer a learned fact (preferring the student's domain) and store it in memory."""
        teacher_model = self.get_model(teacher.citizen_id)
        if not teacher_model.knowledge:
            return None

        student_model = self.get_model(student.citizen_id)
        known_topics = student_model.learned_topic_names()
        novel_candidates = [
            k for k in teacher_model.knowledge
            if k.get("topic", "").strip().lower() not in known_topics
        ]
        if not novel_candidates:
            return None

        # Prefer sharing knowledge inside the student's own occupation domain
        novel = next(
            (k for k in novel_candidates if is_topic_in_domain(k.get("topic", ""), student.occupation)),
            novel_candidates[0],
        )

        domain_name, skill, in_domain = classify_domain_for_topic(
            novel["topic"],
            preferred_occupation=student.occupation,
        )
        ts = (
            world_time.isoformat(timespec="seconds")
            if isinstance(world_time, datetime)
            else str(world_time)
        )
        shared_item = {
            "topic": novel["topic"],
            "curriculum_topic": novel["topic"] if is_topic_in_domain(novel["topic"], student.occupation) else None,
            "summary": novel["summary"],
            "source_url": novel.get("source_url", ""),
            "source": f"peer:{teacher.name}",
            "domain": domain_name,
            "skill": skill,
            "in_domain": in_domain,
            "learned_at": ts,
        }
        student_model.add_knowledge(shared_item, skill_gain=5.0 if in_domain else 2.5)
        student.current_thought = f"Learned about {novel['topic']} from {teacher.name}!"[:140]

        if memory_system is not None:
            tags = [teacher.name.lower(), skill, domain_name.lower()]
            if in_domain:
                tags.append("domain")
            memory_system.record_learned_memory(
                citizen=student,
                topic=novel["topic"],
                summary=f"{novel['summary']} (taught by {teacher.name})",
                world_time=world_time,
                source=f"peer:{teacher.name}",
                importance=9 if in_domain else 8,
                tags=tags,
            )
        return shared_item

    @staticmethod
    def _distill_insight(
        citizen: Any,
        article: dict[str, Any],
        llm_client: Any | None = None,
    ) -> str:
        raw_summary = str(article.get("summary", "")).strip()
        if llm_client is not None and getattr(llm_client, "is_configured", False) and raw_summary:
            try:
                client = llm_client._get_client()
                resp = client.chat.completions.create(
                    model=llm_client.model,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                f"You are {citizen.name}, a {citizen.occupation} in Project Elysium. "
                                "Summarize the provided web article into 1 concise practical insight "
                                "(under 140 characters) relevant to your life or work."
                            ),
                        },
                        {"role": "user", "content": raw_summary[:1000]},
                    ],
                    temperature=0.5,
                    max_tokens=80,
                )
                distilled = (resp.choices[0].message.content or "").strip()
                if distilled:
                    return distilled[:420]
            except Exception:
                pass
        if len(raw_summary) <= 420:
            return raw_summary
        cut = raw_summary[:420]
        last_end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
        if last_end >= 200:
            return cut[: last_end + 1].strip()
        return cut.rsplit(" ", 1)[0].rstrip(",;:") + "..."

    def save(self, file_path: Path) -> None:
        file_path = Path(file_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "models": {cid: model.to_dict() for cid, model in self.models.items()},
            "replay_buffer": self.replay_buffer[-500:],
        }
        tmp = file_path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as file:
            json.dump(payload, file, indent=4, ensure_ascii=False)
        tmp.replace(file_path)

    @classmethod
    def load(cls, file_path: Path, web_fetcher: Any | None = None) -> LearningSystem:
        system = cls(web_fetcher=web_fetcher)
        file_path = Path(file_path)
        if not file_path.exists():
            return system
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        for cid, model_data in data.get("models", {}).items():
            system.models[cid] = CitizenLearningModel.from_dict(model_data)
        system.replay_buffer = list(data.get("replay_buffer", []))[-500:]
        return system
