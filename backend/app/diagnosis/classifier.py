"""Loads the trained artifact once per process.

Returns None, rather than raising, when no model has been trained. The
engine factory then falls back to RuleEngine, which is the whole point of
having a guaranteed fallback.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

from app.core.model_artifact import ModelArtifact

logger = logging.getLogger(__name__)

ARTIFACT_PATH = Path(__file__).parent / "artifacts" / "model.joblib"


@lru_cache(maxsize=1)
def load_artifact(path: str = str(ARTIFACT_PATH)) -> ModelArtifact | None:
    if not Path(path).exists():
        logger.info("No model artifact at %s. The ML engine is unavailable.", path)
        return None
    try:
        return ModelArtifact.load(Path(path))
    except Exception:
        # A corrupt file or a scikit-learn version mismatch. Log it, fall back.
        logger.exception("Could not load the model artifact at %s", path)
        return None
