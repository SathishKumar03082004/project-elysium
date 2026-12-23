"""Pure-Python Proximal Policy Optimization (PPO-Clip) actor-critic agent."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any


def center_features(features: list[float]) -> list[float]:
    """Keep bias at 1.0 and center normalized [0, 1] state features around 0.0."""
    if not features:
        return []
    return [features[0]] + [val - 0.5 for val in features[1:]]


def softmax(logits: list[float], valid_mask: list[bool] | None = None) -> list[float]:
    """Compute numerically stable (optionally masked) softmax probabilities."""
    active_logits = [
        z for i, z in enumerate(logits) if valid_mask is None or valid_mask[i]
    ]
    if not active_logits:
        n = len(logits)
        return [1.0 / n] * n if n else []

    max_z = max(active_logits)
    exps = [
        math.exp(max(-30.0, min(30.0, z - max_z)))
        if (valid_mask is None or valid_mask[i])
        else 0.0
        for i, z in enumerate(logits)
    ]
    total = sum(exps)
    if total <= 0.0:
        count = sum(1 for i in range(len(logits)) if valid_mask is None or valid_mask[i])
        return [
            (1.0 / count) if (valid_mask is None or valid_mask[i]) else 0.0
            for i in range(len(logits))
        ]
    return [e / total for e in exps]


def compute_gae(
    rewards: list[float],
    values: list[float],
    next_values: list[float],
    dones: list[bool],
    gamma: float = 0.95,
    gae_lambda: float = 0.92,
) -> tuple[list[float], list[float]]:
    """Compute Generalized Advantage Estimation (GAE-lambda) and value targets."""
    t_len = len(rewards)
    advantages = [0.0] * t_len
    gae = 0.0

    for t in range(t_len - 1, -1, -1):
        not_done = 0.0 if dones[t] else 1.0
        delta = rewards[t] + gamma * next_values[t] * not_done - values[t]
        gae = delta + gamma * gae_lambda * not_done * gae
        advantages[t] = gae

    returns = [adv + val for adv, val in zip(advantages, values)]
    return advantages, returns


def normalize_advantages(advantages: list[float]) -> list[float]:
    """Normalize advantages to zero mean and unit variance for stable PPO updates."""
    n = len(advantages)
    if n <= 1:
        return list(advantages)
    mean = sum(advantages) / n
    var = sum((a - mean) ** 2 for a in advantages) / n
    std = math.sqrt(var)
    if std < 1e-6:
        return [a - mean for a in advantages]
    return [(a - mean) / (std + 1e-8) for a in advantages]


@dataclass
class PPOAgent:
    """Linear-softmax Actor + Linear Critic trained with PPO-Clip and GAE-lambda."""

    actions: tuple[str, ...]
    n_features: int
    actor_weights: dict[str, list[float]] = field(default_factory=dict)
    critic_weights: list[float] = field(default_factory=list)
    actor_lr: float = 0.28
    critic_lr: float = 0.16
    gamma: float = 0.95
    gae_lambda: float = 0.92
    clip_epsilon: float = 0.2
    entropy_coef: float = 0.02
    ppo_epochs: int = 4
    mini_batch_size: int = 16
    max_weight: float = 4.5
    max_grad_norm: float = 3.0
    rollout_size: int = 16
    rollout_buffer: list[dict[str, Any]] = field(default_factory=list)

    # Diagnostic telemetry
    updates: int = 0
    last_policy_loss: float = 0.0
    last_value_loss: float = 0.0
    last_entropy: float = 0.0
    last_clip_fraction: float = 0.0
    last_approx_kl: float = 0.0

    def __post_init__(self) -> None:
        self.actions = tuple(self.actions)
        for action in self.actions:
            if action not in self.actor_weights or len(self.actor_weights[action]) != self.n_features:
                self.actor_weights[action] = [0.0] * self.n_features
        if len(self.critic_weights) != self.n_features:
            self.critic_weights = [0.0] * self.n_features

    def _logits(self, centered: list[float]) -> list[float]:
        return [
            sum(w * x for w, x in zip(self.actor_weights[a], centered))
            for a in self.actions
        ]

    def value(self, features: list[float]) -> float:
        centered = center_features(features)
        return sum(w * x for w, x in zip(self.critic_weights, centered))

    def action_probs(
        self,
        features: list[float],
        valid_actions: list[str] | None = None,
    ) -> dict[str, float]:
        centered = center_features(features)
        logits = self._logits(centered)
        valid_set = set(valid_actions) if valid_actions is not None else None
        mask = [a in valid_set for a in self.actions] if valid_set is not None else None
        probs = softmax(logits, mask)
        return {a: p for a, p in zip(self.actions, probs)}

    def log_prob(
        self,
        features: list[float],
        action: str,
        valid_actions: list[str] | None = None,
    ) -> tuple[float, float, list[float]]:
        """Return (log_prob(action|s), entropy(pi|s), full_prob_list)."""
        centered = center_features(features)
        logits = self._logits(centered)
        valid_set = set(valid_actions) if valid_actions is not None else None
        mask = [a in valid_set for a in self.actions] if valid_set is not None else None
        probs = softmax(logits, mask)
        idx = self.actions.index(action)
        p_a = max(probs[idx], 1e-12)
        entropy = -sum(p * math.log(max(p, 1e-12)) for p in probs if p > 0.0)
        return math.log(p_a), entropy, probs

    def select_action(
        self,
        features: list[float],
        valid_actions: list[str] | None = None,
        rng: random.Random | None = None,
        deterministic: bool = False,
    ) -> tuple[str, float, float]:
        """Sample (or argmax) a valid action and return (action, log_prob, state_value)."""
        probs_map = self.action_probs(features, valid_actions=valid_actions)
        candidates = [a for a in self.actions if (valid_actions is None or a in valid_actions)]
        if not candidates:
            candidates = [self.actions[0]]

        if deterministic:
            chosen = max(candidates, key=lambda a: probs_map[a])
        else:
            r = (rng.random() if rng is not None else random.random())
            cumulative = 0.0
            chosen = candidates[-1]
            for a in candidates:
                cumulative += probs_map[a]
                if r <= cumulative:
                    chosen = a
                    break

        log_p = math.log(max(probs_map[chosen], 1e-12))
        val = self.value(features)
        return chosen, log_p, val

    def store_transition(
        self,
        features: list[float],
        action: str,
        reward: float,
        next_features: list[float],
        done: bool = False,
        valid_actions: list[str] | None = None,
        old_log_prob: float | None = None,
        value: float | None = None,
        auto_update: bool = True,
    ) -> dict[str, float] | None:
        """Append a transition to the PPO rollout buffer; optionally run update when full."""
        if action not in self.actor_weights:
            return None

        if old_log_prob is None:
            old_log_prob, _, _ = self.log_prob(features, action, valid_actions=valid_actions)
        if value is None:
            value = self.value(features)

        self.rollout_buffer.append({
            "features": list(features),
            "action": action,
            "reward": float(reward),
            "next_features": list(next_features),
            "done": bool(done),
            "valid_actions": list(valid_actions) if valid_actions is not None else None,
            "old_log_prob": float(old_log_prob),
            "value": float(value),
        })

        # Keep buffer bounded if auto_update is disabled
        if len(self.rollout_buffer) > max(256, self.rollout_size * 8):
            self.rollout_buffer = self.rollout_buffer[-max(256, self.rollout_size * 8):]

        if auto_update and len(self.rollout_buffer) >= self.rollout_size:
            return self.update_from_buffer()
        return None

    def update_from_buffer(
        self,
        ppo_epochs: int | None = None,
        rng: random.Random | None = None,
    ) -> dict[str, float]:
        """Run PPO-Clip actor-critic optimization over the collected rollout buffer."""
        batch = self.rollout_buffer
        if not batch:
            return self.metrics()

        self.rollout_buffer = []
        return self.update(batch, ppo_epochs=ppo_epochs, rng=rng)

    def update(
        self,
        rollout: list[dict[str, Any]],
        ppo_epochs: int | None = None,
        rng: random.Random | None = None,
    ) -> dict[str, float]:
        """Optimize actor and critic using GAE-lambda advantages and PPO-Clip."""
        if not rollout:
            return self.metrics()

        epochs = ppo_epochs if ppo_epochs is not None else self.ppo_epochs
        rewards = [step["reward"] for step in rollout]
        values = [step["value"] for step in rollout]
        next_values = [self.value(step["next_features"]) for step in rollout]
        dones = [bool(step.get("done", False)) for step in rollout]

        raw_advantages, returns = compute_gae(
            rewards=rewards,
            values=values,
            next_values=next_values,
            dones=dones,
            gamma=self.gamma,
            gae_lambda=self.gae_lambda,
        )
        advantages = normalize_advantages(raw_advantages)

        indices = list(range(len(rollout)))
        shuffler = rng if rng is not None else random.Random(0)
        mb_size = max(1, min(self.mini_batch_size, len(rollout)))

        total_policy_loss = 0.0
        total_value_loss = 0.0
        total_entropy = 0.0
        total_kl = 0.0
        total_clipped = 0
        total_samples = 0

        for _ in range(max(1, epochs)):
            shuffler.shuffle(indices)
            for start in range(0, len(indices), mb_size):
                mb = indices[start : start + mb_size]
                if not mb:
                    continue

                actor_grad = {a: [0.0] * self.n_features for a in self.actions}
                critic_grad = [0.0] * self.n_features
                inv_n = 1.0 / len(mb)

                for idx in mb:
                    step = rollout[idx]
                    features = step["features"]
                    centered = center_features(features)
                    action = step["action"]
                    valid_actions = step.get("valid_actions")
                    old_log_p = step["old_log_prob"]
                    adv = advantages[idx]
                    ret = returns[idx]

                    new_log_p, entropy, probs = self.log_prob(
                        features,
                        action,
                        valid_actions=valid_actions,
                    )
                    log_ratio = max(-10.0, min(10.0, new_log_p - old_log_p))
                    ratio = math.exp(log_ratio)
                    clipped_ratio = max(1.0 - self.clip_epsilon, min(1.0 + self.clip_epsilon, ratio))

                    surr1 = ratio * adv
                    surr2 = clipped_ratio * adv
                    policy_obj = min(surr1, surr2)
                    total_policy_loss -= policy_obj

                    is_clipped = (
                        (adv > 0.0 and ratio > 1.0 + self.clip_epsilon)
                        or (adv < 0.0 and ratio < 1.0 - self.clip_epsilon)
                    )
                    if is_clipped:
                        total_clipped += 1

                    # Approximate KL divergence: E[(r - 1) - log(r)] >= 0
                    total_kl += (ratio - 1.0) - log_ratio
                    total_entropy += entropy
                    total_samples += 1

                    # Actor gradient (gradient ASCENT on clipped surrogate + entropy bonus)
                    action_idx = self.actions.index(action)
                    valid_set = set(valid_actions) if valid_actions is not None else None
                    for a_idx, a_name in enumerate(self.actions):
                        if valid_set is not None and a_name not in valid_set:
                            continue
                        p_a = probs[a_idx]
                        g_vec = actor_grad[a_name]

                        surr_coeff = (
                            0.0
                            if is_clipped
                            else ratio * adv * ((1.0 if a_idx == action_idx else 0.0) - p_a)
                        )
                        ent_coeff = 0.0
                        if p_a > 1e-12:
                            ent_coeff = -self.entropy_coef * p_a * (math.log(p_a) + entropy)

                        coeff = (surr_coeff + ent_coeff) * inv_n
                        for f_i, x_i in enumerate(centered):
                            g_vec[f_i] += coeff * x_i

                    # Critic gradient (gradient DESCENT on 0.5 * (V(s) - R)^2)
                    v_pred = sum(w * x for w, x in zip(self.critic_weights, centered))
                    v_err = v_pred - ret
                    total_value_loss += 0.5 * v_err * v_err
                    for f_i, x_i in enumerate(centered):
                        critic_grad[f_i] += (v_err * x_i) * inv_n

                # Clip actor gradient norm for stability & apply ascent step
                actor_norm = math.sqrt(
                    sum(g * g for vec in actor_grad.values() for g in vec)
                )
                actor_scale = (
                    self.max_grad_norm / actor_norm
                    if actor_norm > self.max_grad_norm
                    else 1.0
                )
                for a_name in self.actions:
                    w = self.actor_weights[a_name]
                    g = actor_grad[a_name]
                    for f_i in range(self.n_features):
                        w[f_i] = max(
                            -self.max_weight,
                            min(self.max_weight, w[f_i] + self.actor_lr * g[f_i] * actor_scale),
                        )

                # Clip critic gradient norm & apply descent step
                critic_norm = math.sqrt(sum(g * g for g in critic_grad))
                critic_scale = (
                    self.max_grad_norm / critic_norm
                    if critic_norm > self.max_grad_norm
                    else 1.0
                )
                for f_i in range(self.n_features):
                    self.critic_weights[f_i] = max(
                        -self.max_weight,
                        min(
                            self.max_weight,
                            self.critic_weights[f_i] - self.critic_lr * critic_grad[f_i] * critic_scale,
                        ),
                    )

            self.updates += 1

        denom = max(1, total_samples)
        self.last_policy_loss = round(total_policy_loss / denom, 4)
        self.last_value_loss = round(total_value_loss / denom, 4)
        self.last_entropy = round(total_entropy / denom, 4)
        self.last_clip_fraction = round(total_clipped / denom, 4)
        self.last_approx_kl = round(max(0.0, total_kl / denom), 5)
        return self.metrics()

    def metrics(self) -> dict[str, Any]:
        return {
            "updates": self.updates,
            "policy_loss": self.last_policy_loss,
            "value_loss": self.last_value_loss,
            "entropy": self.last_entropy,
            "clip_fraction": self.last_clip_fraction,
            "approx_kl": self.last_approx_kl,
            "clip_epsilon": self.clip_epsilon,
            "gae_lambda": self.gae_lambda,
            "gamma": self.gamma,
            "ppo_epochs": self.ppo_epochs,
            "buffer_size": len(self.rollout_buffer),
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "actions": list(self.actions),
            "n_features": self.n_features,
            "actor_weights": self.actor_weights,
            "critic_weights": self.critic_weights,
            "actor_lr": self.actor_lr,
            "critic_lr": self.critic_lr,
            "gamma": self.gamma,
            "gae_lambda": self.gae_lambda,
            "clip_epsilon": self.clip_epsilon,
            "entropy_coef": self.entropy_coef,
            "ppo_epochs": self.ppo_epochs,
            "mini_batch_size": self.mini_batch_size,
            "rollout_size": self.rollout_size,
            "rollout_buffer": self.rollout_buffer[-64:],
            "updates": self.updates,
            "last_policy_loss": self.last_policy_loss,
            "last_value_loss": self.last_value_loss,
            "last_entropy": self.last_entropy,
            "last_clip_fraction": self.last_clip_fraction,
            "last_approx_kl": self.last_approx_kl,
        }

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
        default_actions: tuple[str, ...],
        default_n_features: int,
    ) -> PPOAgent:
        actions = tuple(data.get("actions", default_actions))
        n_features = int(data.get("n_features", default_n_features))
        return cls(
            actions=actions,
            n_features=n_features,
            actor_weights=data.get("actor_weights", {}),
            critic_weights=list(data.get("critic_weights", [])),
            actor_lr=float(data.get("actor_lr", 0.28)),
            critic_lr=float(data.get("critic_lr", 0.16)),
            gamma=float(data.get("gamma", 0.95)),
            gae_lambda=float(data.get("gae_lambda", 0.92)),
            clip_epsilon=float(data.get("clip_epsilon", 0.2)),
            entropy_coef=float(data.get("entropy_coef", 0.02)),
            ppo_epochs=int(data.get("ppo_epochs", 4)),
            mini_batch_size=int(data.get("mini_batch_size", 16)),
            rollout_size=int(data.get("rollout_size", 16)),
            rollout_buffer=list(data.get("rollout_buffer", [])),
            updates=int(data.get("updates", 0)),
            last_policy_loss=float(data.get("last_policy_loss", 0.0)),
            last_value_loss=float(data.get("last_value_loss", 0.0)),
            last_entropy=float(data.get("last_entropy", 0.0)),
            last_clip_fraction=float(data.get("last_clip_fraction", 0.0)),
            last_approx_kl=float(data.get("last_approx_kl", 0.0)),
        )
