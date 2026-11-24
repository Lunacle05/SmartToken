"""Immutable label routing and historical (not prospective) target metrics."""
from __future__ import annotations

LABELS = (
    'coding', 'math', 'reasoning', 'knowledge',
    'multimodal', 'multilingual', 'agents', 'instruction_following',
)
RESEARCH_LABELS = ('agents', 'coding', 'knowledge', 'multilingual', 'instruction_following')
V5_LABELS = ('reasoning', 'math', 'multimodal')
HISTORICAL_TARGETS = {
    'agents': 0.7530562347188264,
    'coding': 0.8295687885010267,
    'reasoning': 0.7916666666666666,
    'knowledge': 0.842051017778923,
    'math': 0.8157894736842105,
    'multilingual': 0.9205175600739371,
    'multimodal': 0.8571428571428571,
    'instruction_following': 0.7536865101037684,
}
EXPECTED_RESEARCH_FAMILY = {
    'agents': 'F1_EARLY_LR',
    'coding': 'F1_EARLY_LR',
    'knowledge': 'F0_EMBED_LR',
    'multilingual': 'F0_EMBED_LR',
    'instruction_following': 'F1_EARLY_LR',
}
RESEARCH_FAMILY_TO_PRED_PREFIX = {
    'F0_EMBED_LR': 'f0',
    'F1_EARLY_LR': 'f1',
    'F2_LATE_FUSION': 'f2',
}
