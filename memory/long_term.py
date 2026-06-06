"""
Long-Term Memory — Persistent JSON Knowledge Base
──────────────────────────────────────────────────
Stores the best-discovered public health policies, their epidemiological
outcomes, and a full audit trail of all optimization runs across sessions.

Implements cross-session continuous improvement: each new run loads the
best known policy baseline from disk and tries to beat it.
"""

import os
import json
import logging
from typing import Any

logger = logging.getLogger(__name__)

DEFAULT_MEMORY = {
    "best_utility_score": -999_999.0,
    "best_policy": {
        "transmission_prob": 0.08,
        "mask_mandate": False,
        "use_dynamic_lockdown": False,
        "vaccination_campaign": False,
        "vaccination_rate": 0,
    },
    "best_metrics": {
        "peak_active_rate": 48,
        "total_deceased":   42,
        "gridlock_days":    18.0,
        "utility_score":   -999_999.0,
    },
    "runs_history": [],
}


class LongTermMemory:
    """
    Persistent cross-session policy knowledge base.

    Storage: JSON file at `filepath` (default: policy_memory.json).
    All I/O is wrapped in try/except to guarantee execution safety.

    Example
    -------
    >>> mem = LongTermMemory()
    >>> mem.update_best(policy={...}, metrics={...}, score=-3200.0)
    >>> print(mem.best_score)
    -3200.0
    """

    def __init__(self, filepath: str = "policy_memory.json"):
        self.filepath = filepath
        self.memory   = self._load()

    # ── Persistence ──────────────────────────────────────────────

    def _load(self) -> dict:
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    logger.info(f"[LTM] Loaded memory from {self.filepath}")
                    return data
            except Exception as e:
                logger.warning(f"[LTM] Failed to load {self.filepath}: {e}. Using defaults.")
        return dict(DEFAULT_MEMORY)

    def save(self):
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self.memory, f, indent=2)
            logger.debug(f"[LTM] Saved memory to {self.filepath}")
        except Exception as e:
            logger.error(f"[LTM] Write failed: {e}")

    # ── Update logic ─────────────────────────────────────────────

    def update_best(self, policy: dict[str, Any], metrics: dict[str, Any], score: float):
        """
        Record a new optimization run. If it beats the all-time best,
        update the champion policy and metrics.
        """
        if score > self.memory["best_utility_score"]:
            self.memory["best_utility_score"] = score
            self.memory["best_policy"]        = dict(policy)
            self.memory["best_metrics"]       = {**metrics, "utility_score": score}
            logger.info(f"[LTM] New best policy! Score: {score:.2f}")

        self.memory["runs_history"].append({
            "policy":  dict(policy),
            "metrics": dict(metrics),
            "score":   score,
        })
        self.save()

    # ── Convenience properties ────────────────────────────────────

    @property
    def best_score(self) -> float:
        return self.memory["best_utility_score"]

    @property
    def best_policy(self) -> dict:
        return dict(self.memory["best_policy"])

    @property
    def best_metrics(self) -> dict:
        return dict(self.memory["best_metrics"])

    @property
    def runs_count(self) -> int:
        return len(self.memory["runs_history"])

    def summary_string(self) -> str:
        return (
            f"Best score: {self.best_score:,.2f} pts | "
            f"Total runs: {self.runs_count} | "
            f"Best policy — Mask: {self.best_policy.get('mask_mandate')} | "
            f"Lockdown: {self.best_policy.get('use_dynamic_lockdown')} | "
            f"Vaccines: {self.best_policy.get('vaccination_campaign')} "
            f"({self.best_policy.get('vaccination_rate')}/day)"
        )
