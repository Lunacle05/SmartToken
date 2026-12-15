"""Explicit MOCK classifier for a classroom demo; NOT a trained ML model.

Rule confidences are synthetic indicators; do not report them as calibrated ML
confidence or use them for quantitative F1 / model quality claims.
"""
from __future__ import annotations
import re


class DemoRuleClassifier:
    """Very small deterministic fixture to keep task-planning UI testable offline."""
    _CUES = {
        "agents": r"(?:agent|代理|调用工具|自动执行|工具调用)",
        "coding": r"(?:python|javascript|sql|编程|代码|脚本|程序)",
        "reasoning": r"(?:推理|分析|解释|比较|论证|评估|原因|建议|总结|根据)",
        "knowledge": r"(?:知识|文档|资料|信息|介绍|收据|概念|事实)",
        "math": r"(?:计算|增长率|税额|数学|公式|数字|概率|百分比)",
        "multilingual": r"(?:翻译|中文|英文|法文|语言|translate|english|chinese)",
        "multimodal": r"(?:图片|图像|视频|音频|收据|识别图|ocr|image|video)",
        "instruction_following": r"(?:格式|表格|要点|列表|步骤|不少于|最多|至少|json|markdown|csv)",
    }

    def classify(self, text: str, context: str = "") -> dict:
        labels = [dim for dim, pat in self._CUES.items() if re.search(pat, text, re.I)]
        if not labels:
            labels = ["instruction_following"]  # DEMO ONLY; never infer this in production.
        return {"dimensions": labels,
                "dimension_confidence": {dim: 0.75 for dim in labels}}
