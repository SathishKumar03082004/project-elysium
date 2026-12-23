"""Online reinforcement learning (contextual Q-learning) and internet knowledge learning for citizens."""

from __future__ import annotations

import json
import math
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any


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
    if activity == "work" and 8 <= hour < 17 and post.energy > 30 and post.hunger < 75:
        reward += 0.85 * (citizen.personality.discipline / 100.0)
    if activity == "sleep" and (hour >= 22 or hour < 6) and pre_needs["energy"] < 85:
        reward += 0.65
    if activity == "eat" and pre_needs["hunger"] >= 50:
        reward += 0.8
    if activity == "socialize" and pre_needs["social"] >= 45:
        reward += 0.6 * (citizen.personality.sociability / 100.0)
    if activity == "walk" and pre_needs["happiness"] < 80:
        reward += 0.45 * (citizen.personality.curiosity / 100.0)

    # Penalize neglecting urgent physiological needs or doing unneeded recovery
    if pre_needs["hunger"] >= 65 and activity != "eat":
        reward -= 1.8
    if pre_needs["energy"] <= 30 and activity != "sleep":
        reward -= 1.8
    if pre_needs["social"] >= 70 and activity != "socialize" and pre_needs["hunger"] < 65 and pre_needs["energy"] > 30:
        reward -= 0.7
    if activity == "eat" and pre_needs["hunger"] < 35:
        reward -= 1.0
    if activity == "sleep" and pre_needs["energy"] > 75 and not (hour >= 22 or hour < 6):
        reward -= 1.0
    if activity == "socialize" and pre_needs["social"] < 35:
        reward -= 0.8

    if citizen.status != "alive":
        reward -= 5.0
    elif citizen.life_state == "critical":
        reward -= 1.0

    return max(-5.0, min(5.0, reward))


@dataclass
class CitizenLearningModel:
    """Per-citizen linear Q-learning weights, experience stats, and learned knowledge."""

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

    def __post_init__(self) -> None:
        n_features = len(FEATURE_NAMES)
        for action in ACTIONS:
            if action not in self.weights or len(self.weights[action]) != n_features:
                self.weights[action] = [0.0] * n_features
            self.action_counts.setdefault(action, 0)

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

    def add_knowledge(self, item: dict[str, Any], max_items: int = 15) -> None:
        topic = item.get("topic", "").strip().lower()
        self.knowledge = [k for k in self.knowledge if k.get("topic", "").strip().lower() != topic]
        self.knowledge.insert(0, item)
        self.knowledge = self.knowledge[:max_items]

        skill = item.get("skill")
        if skill:
            self.skills[skill] = round(min(100.0, self.skills.get(skill, 0.0) + 5.0), 1)

    def top_action(self, features: list[float]) -> str:
        scores = self.predict_scores(features)
        return max(scores.items(), key=lambda pair: pair[1])[0]

    def summary(self) -> dict[str, Any]:
        return {
            "episodes": self.episodes,
            "avg_reward": self.avg_reward,
            "epsilon": round(self.epsilon, 3),
            "skills": dict(self.skills),
            "insights": self.learned_insights(),
            "action_counts": dict(self.action_counts),
            "knowledge_count": len(self.knowledge),
            "knowledge": self.knowledge[:5],
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "citizen_id": self.citizen_id,
            "weights": self.weights,
            "episodes": self.episodes,
            "total_reward": self.total_reward,
            "learning_rate": self.learning_rate,
            "discount": self.discount,
            "epsilon": self.epsilon,
            "knowledge": self.knowledge,
            "skills": self.skills,
            "action_counts": self.action_counts,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CitizenLearningModel:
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
        )


class LearningSystem:
    """Coordinates online Q-learning, batch replay training, and internet knowledge acquisition."""

    OCCUPATION_TOPICS = {
        "Researcher": ("Artificial intelligence", "research"),
        "Engineer": ("Renewable energy", "engineering"),
        "Farmer": ("Hydroponics", "agriculture"),
        "Teacher": ("Cognitive science", "education"),
        "Builder": ("Sustainable architecture", "construction"),
        "Doctor": ("Preventive healthcare", "medicine"),
        "Artist": ("Generative art", "creativity"),
        "Scientist": ("Exoplanet", "science"),
        "Merchant": ("Supply chain", "commerce"),
        "Writer": ("World literature", "writing"),
    }

    def __init__(self, web_fetcher: Any | None = None) -> None:
        self.models: dict[str, CitizenLearningModel] = {}
        self.replay_buffer: list[dict[str, Any]] = []
        self.web_fetcher = web_fetcher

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
        epochs: int = 30,
        seed: int = 42,
        memory_system: Any | None = None,
        world_time: datetime | str | None = None,
    ) -> dict[str, Any]:
        """Train every citizen's Q-model with UCB + experience replay and store insights in memory."""
        from copy import deepcopy

        rng = random.Random(seed)
        results: dict[str, dict[str, Any]] = {}

        for citizen in registry.get_all():
            model = self.get_model(citizen.citizen_id)
            sim_citizen = deepcopy(citizen)
            sim_citizen.status = "alive"

            for epoch in range(epochs):
                sim_citizen.needs.hunger = rng.uniform(5.0, 90.0)
                sim_citizen.needs.energy = rng.uniform(10.0, 100.0)
                sim_citizen.needs.social = rng.uniform(5.0, 90.0)
                sim_citizen.needs.happiness = rng.uniform(30.0, 95.0)
                sim_citizen.needs.health = rng.uniform(60.0, 100.0)
                sim_citizen.needs.comfort = rng.uniform(40.0, 100.0)

                hour = (epoch * 3 + rng.randint(0, 2)) % 24
                sim_time = datetime(1, 1, 1, hour, 0, 0)
                features = extract_state_features(sim_citizen, sim_time, crowd_density=0.4)

                valid_actions = [a for a in ACTIONS if activity_system.can_perform(sim_citizen, a)]
                if not valid_actions:
                    valid_actions = ["idle"]

                if rng.random() < model.epsilon:
                    action = rng.choice(valid_actions)
                else:
                    action = model.select_ucb_action(features, valid_actions)

                pre_needs = {
                    "hunger": sim_citizen.needs.hunger,
                    "energy": sim_citizen.needs.energy,
                    "social": sim_citizen.needs.social,
                    "happiness": sim_citizen.needs.happiness,
                    "health": sim_citizen.needs.health,
                }
                duration = 0.5 if action in {"eat", "walk"} else 1.5
                needs_system.apply_activity(sim_citizen, action, duration)
                if sim_citizen.status != "alive":
                    sim_citizen.status = "alive"
                    sim_citizen.needs.health = 70.0

                next_time = sim_time + timedelta(hours=duration)
                next_features = extract_state_features(sim_citizen, next_time, crowd_density=0.4)
                reward = compute_transition_reward(pre_needs, action, sim_citizen, sim_time)
                next_valid = [a for a in ACTIONS if activity_system.can_perform(sim_citizen, a)] or ["idle"]
                model.update(features, action, reward, next_features, valid_next_actions=next_valid)

            # Also replay stored real experiences for this citizen
            citizen_replays = [r for r in self.replay_buffer if r["citizen_id"] == citizen.citizen_id]
            for exp in citizen_replays[-25:]:
                model.update(exp["features"], exp["action"], exp["reward"], exp["next_features"])

            insights = model.learned_insights()
            if memory_system is not None:
                memory_system.record_learned_memory(
                    citizen=citizen,
                    topic="Behavior Policy",
                    summary=(
                        f"Trained {epochs} epochs (avg reward {model.avg_reward:+.2f}): "
                        f"{', '.join(insights[:3])}."
                    ),
                    world_time=world_time or "0001-01-01T08:00:00",
                    source="rl-training",
                    importance=8,
                    tags=["rl", "policy", "training"],
                )

            # Compute daytime preference snapshot
            day_probe = extract_state_features(citizen, datetime(1, 1, 1, 11, 0), crowd_density=0.4)
            results[citizen.citizen_id] = {
                "name": citizen.name,
                "episodes": model.episodes,
                "avg_reward": model.avg_reward,
                "epsilon": round(model.epsilon, 3),
                "top_day_action": model.top_action(day_probe),
                "insights": insights,
            }

        return {
            "epochs": epochs,
            "citizens_trained": len(results),
            "results": results,
        }

    def default_topic_for(self, citizen: Any) -> tuple[str, str]:
        return self.OCCUPATION_TOPICS.get(citizen.occupation, ("Urban planning", "general"))

    def learn_from_internet(
        self,
        citizen: Any,
        topic: str | None = None,
        world_time: datetime | str | None = None,
        memory_system: Any | None = None,
        llm_client: Any | None = None,
    ) -> dict[str, Any]:
        """Fetch live knowledge from the internet and teach it to a citizen."""
        if self.web_fetcher is None:
            from elysium.intelligence.web_learner import WebKnowledgeFetcher

            self.web_fetcher = WebKnowledgeFetcher()

        default_topic, skill = self.default_topic_for(citizen)
        chosen_topic = (topic or "").strip() or default_topic

        article = self.web_fetcher.fetch_topic(chosen_topic)
        insight = self._distill_insight(citizen, article, llm_client=llm_client)

        ts = (
            world_time.isoformat(timespec="seconds")
            if isinstance(world_time, datetime)
            else str(world_time or "0001-01-01T08:00:00")
        )

        knowledge_item = {
            "topic": article["title"],
            "summary": insight,
            "source_url": article.get("url", ""),
            "source": article.get("source", "web"),
            "skill": skill,
            "learned_at": ts,
        }

        model = self.get_model(citizen.citizen_id)
        model.add_knowledge(knowledge_item)

        # Small positive reward + happiness boost for satisfying curiosity
        citizen.needs.happiness = min(100.0, citizen.needs.happiness + 3.0)
        citizen.current_thought = f"Learned about {article['title']}: {insight[:90]}"[:140]
        citizen.current_goal = f"Apply {article['title'][:28]} knowledge"

        if memory_system is not None:
            memory_system.record_learned_memory(
                citizen=citizen,
                topic=article["title"],
                summary=insight,
                world_time=world_time or ts,
                source=article.get("source", "internet"),
                importance=8,
                tags=[skill],
            )

        return knowledge_item

    def share_knowledge(
        self,
        teacher: Any,
        student: Any,
        world_time: datetime | str,
        memory_system: Any | None = None,
    ) -> dict[str, Any] | None:
        """Transfer one learned fact from teacher to student and store it in student's memory."""
        teacher_model = self.get_model(teacher.citizen_id)
        if not teacher_model.knowledge:
            return None

        student_model = self.get_model(student.citizen_id)
        known_topics = {k.get("topic", "").strip().lower() for k in student_model.knowledge}

        novel = next(
            (k for k in teacher_model.knowledge if k.get("topic", "").strip().lower() not in known_topics),
            None,
        )
        if novel is None:
            return None

        ts = (
            world_time.isoformat(timespec="seconds")
            if isinstance(world_time, datetime)
            else str(world_time)
        )
        shared_item = {
            "topic": novel["topic"],
            "summary": novel["summary"],
            "source_url": novel.get("source_url", ""),
            "source": f"peer:{teacher.name}",
            "skill": novel.get("skill", "general"),
            "learned_at": ts,
        }
        student_model.add_knowledge(shared_item)
        student.current_thought = f"Learned about {novel['topic']} from {teacher.name}!"[:140]

        if memory_system is not None:
            memory_system.record_learned_memory(
                citizen=student,
                topic=novel["topic"],
                summary=f"{novel['summary']} (taught by {teacher.name})",
                world_time=world_time,
                source=f"peer:{teacher.name}",
                importance=8,
                tags=[teacher.name.lower(), novel.get("skill", "general")],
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
                    return distilled[:180]
            except Exception:
                pass
        return (raw_summary[:180] + "...") if len(raw_summary) > 180 else raw_summary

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
