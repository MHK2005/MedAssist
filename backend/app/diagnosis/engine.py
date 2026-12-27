"""Engine selection.

The one place that decides which engine serves a turn. Services call
get_engine() and never import an engine directly, so switching is a
configuration change.

    DIAGNOSIS_ENGINE=rule   RuleEngine. Always works. The default.
    DIAGNOSIS_ENGINE=ml     MlEngine, if a model artifact exists AND every
                            condition it predicts is in the knowledge base.
                            Otherwise RuleEngine, with a warning in the log.

The compatibility check matters: a model trained on DDXPlus served against
the demo knowledge base would rank conditions the database cannot name.
"""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.diagnosis.classifier import load_artifact
from app.diagnosis.interface import DiagnosisEngine
from app.diagnosis.knowledge import load_knowledge_base
from app.diagnosis.llm_extract import make_gemini_extractor
from app.diagnosis.ml_engine import MlEngine
from app.diagnosis.rule_engine import RuleEngine

logger = logging.getLogger(__name__)


def get_engine(db: Session) -> DiagnosisEngine:
    settings = get_settings()
    kb = load_knowledge_base(db)
    llm = make_gemini_extractor(settings)

    if settings.DIAGNOSIS_ENGINE == "ml":
        artifact = load_artifact()
        if artifact is None:
            logger.warning("DIAGNOSIS_ENGINE=ml but no model is trained. Using RuleEngine.")
        elif not all(code in kb.conditions for code in artifact.conditions):
            logger.warning(
                "Model %s predicts conditions missing from the knowledge base. "
                "Run seeds.import_ddxplus. Using RuleEngine.", artifact.version,
            )
        else:
            return MlEngine(kb, artifact, llm)

    return RuleEngine(kb, llm)


def get_fallback_engine(db: Session) -> DiagnosisEngine:
    """RuleEngine, always."""
    return RuleEngine(load_knowledge_base(db))
