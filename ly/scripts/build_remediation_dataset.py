"""Build a remediation training split with agents and instruction-following hard cases."""

from __future__ import annotations

import argparse
import json
import random
import shutil
from pathlib import Path
from typing import Dict, List

import pandas as pd


LABEL_COLS = [
    "coding",
    "math",
    "reasoning",
    "knowledge",
    "multimodal",
    "multilingual",
    "agents",
    "instruction_following",
]


AGENTS_POSITIVE_TEMPLATES = [
    "请调用天气 API 查询明天北京的天气，并把结果整理成 JSON。",
    "帮我搜索最新的机器学习论文，并总结成三个要点。",
    "请打开数据库，查询上周销量，然后生成一张趋势图。",
    "请调用日历 API 创建一个明天上午 10 点的会议。",
    "请访问这个网页并提取标题、作者和发布时间。",
    "请执行这段 Python 代码，并告诉我输出结果。",
    "请调用翻译 API 把这段英文翻译成中文。",
    "请查询这只股票最近一年的价格，并计算月度涨跌幅。",
    "请调用邮件 API 给张三发送一封会议提醒。",
    "请打开地图 API，查询从公司到机场的最短路线。",
    "请调用搜索工具找到这篇论文的 DOI，并整理成 BibTeX。",
    "请访问数据库，找出销量最高的五个产品，并输出表格。",
    "请调用代码执行工具运行这段 SQL，并解释结果。",
    "请调用图片识别 API，识别这张图里的物体并输出 JSON。",
    "请调用文件系统工具，读取这份 CSV 并统计缺失值。",
    "请调用浏览器工具，打开这个链接并总结正文。",
    "请调用短信 API，给客户发送一条预约确认。",
    "请调用支付接口，查询这笔订单的状态。",
    "请调用知识库 API，检索这个产品的保修政策。",
    "请调用日志系统，查询最近一小时的错误并按频率排序。",
]

AGENTS_HARD_NEGATIVE_TEMPLATES = [
    "解释 API 是什么，但不要调用任何工具。",
    "总结函数调用的概念，不要执行操作。",
    "说明如何使用日历，但不要创建事件。",
    "描述数据库查询的原理，但不要查询数据。",
    "解释网页爬虫的工作方式，但不要访问网页。",
    "说明如何调用翻译接口，但不要翻译这段文本。",
    "解释邮件 API 的鉴权流程，但不要发送邮件。",
    "描述地图导航的算法，但不要查询路线。",
    "解释代码执行环境的隔离机制，但不要运行代码。",
    "说明如何读取 CSV 文件，但不要读取任何数据。",
    "解释搜索系统的倒排索引，但不要搜索。",
    "描述图片识别模型的原理，但不要识别图片。",
    "解释支付接口的安全机制，但不要查询订单。",
    "说明日志系统的写入流程，但不要查询日志。",
    "解释短信网关的限流策略，但不要发送短信。",
    "描述知识库检索的向量化流程，但不要检索内容。",
    "解释浏览器沙箱的作用，但不要打开网页。",
    "说明文件系统权限的设计，但不要读取文件。",
    "解释数据库索引的代价，但不要执行查询。",
    "描述 API 网关的鉴权方式，但不要调用接口。",
]

IF_POSITIVE_TEMPLATES = [
    "请用不超过 100 字解释量子计算。",
    "请以 JSON 格式输出三个国家的首都。",
    "请按三个要点总结这篇文章。",
    "请用中文写一首五言绝句，主题是秋天。",
    "请用 Markdown 表格列出五种编程语言的优缺点。",
    "请只用一句话回答这个问题。",
    "请按“背景、问题、方案”三段写一份项目摘要。",
    "请输出 200 字以内的产品介绍。",
    "请用英文写一封不超过 80 词的感谢邮件。",
    "请把答案写成编号列表，每项不超过 15 个字。",
    "请严格按照 YAML 格式输出配置示例。",
    "请用小学生能听懂的话解释光合作用，不超过 50 字。",
    "请用三个关键词概括这段文本。",
    "请以问答形式重写这段说明。",
    "请用倒叙方式写一个 100 字的故事。",
    "请输出一段 Python 代码，并只保留代码，不要解释。",
    "请把这段话改写成正式商务邮件语气。",
    "请用“首先、其次、最后”结构回答。",
    "请输出不超过 5 条建议，每条不超过 20 字。",
    "请用表格比较两种方案的优缺点。",
]

IF_HARD_NEGATIVE_TEMPLATES = [
    "解释量子计算。",
    "列出三个国家的首都。",
    "总结这篇文章。",
    "写一首关于秋天的诗。",
    "比较几种编程语言。",
    "回答这个问题。",
    "写一份项目摘要。",
    "介绍这个产品。",
    "写一封感谢邮件。",
    "概括这段文本。",
    "重写这段说明。",
    "写一个故事。",
    "输出一段 Python 代码。",
    "改写这段话。",
    "回答这个问题。",
    "说明光合作用。",
    "给出几个建议。",
    "比较两种方案。",
    "解释这段代码。",
    "总结这个流程。",
]


def _empty_labels() -> Dict[str, int]:
    return {label: 0 for label in LABEL_COLS}


def _make_rows(
    templates: List[str],
    count: int,
    task_name: str,
    label_overrides: Dict[str, int],
    start_index: int,
) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    for index in range(count):
        template = templates[index % len(templates)]
        labels = _empty_labels()
        labels.update(label_overrides)
        row: Dict[str, object] = {
            "sample_id": f"REMEDIATION-{task_name}-{start_index + index + 1:04d}",
            "source_config": "synthetic_remediation",
            "task_name": task_name,
            "task_id": "",
            "origin_split": "train",
            "group_key": f"remediation::{task_name}::{start_index + index + 1}",
            "turn_index": 0,
            "persona": "",
            "persona_missing": 1,
            "context": "",
            "current_message": template,
            "raw_query": template,
            "normalized_query": template,
            "category": "",
            "conversation_id": "",
            "language_script": "han" if any("\u4e00" <= ch <= "\u9fff" for ch in template) else "latin",
            "needs_language_review": 0,
            "char_len_message": len(template),
            "char_len_context": 0,
            "char_len_total": len(template),
            "has_image_marker": 0,
            "has_image_description": 0,
            "is_simulated_multimodal": 0,
            "has_inner_scaffold": 0,
            "label_source": "synthetic_remediation",
            "none_reason": "",
            "notes": "synthetic remediation hard case",
            "split_group_key": f"remediation::{task_name}::{start_index + index + 1}",
            "_is_evaluation_sample": 0,
            "split": "train",
        }
        row.update(labels)
        rows.append(row)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", default="../data/splits_external_reviewed")
    parser.add_argument("--out-dir", default="../data/splits_remediation_v1")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    source_dir = Path(args.source_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    train = pd.read_parquet(source_dir / "dataA_train.parquet")
    valid = pd.read_parquet(source_dir / "dataA_valid.parquet")
    test = pd.read_parquet(source_dir / "dataA_test.parquet")

    rng = random.Random(args.seed)
    rows: List[Dict[str, object]] = []

    rows.extend(
        _make_rows(
            AGENTS_POSITIVE_TEMPLATES,
            count=300,
            task_name="agents_positive",
            label_overrides={"agents": 1},
            start_index=0,
        )
    )
    rows.extend(
        _make_rows(
            AGENTS_HARD_NEGATIVE_TEMPLATES,
            count=300,
            task_name="agents_hard_negative",
            label_overrides={},
            start_index=300,
        )
    )
    rows.extend(
        _make_rows(
            IF_POSITIVE_TEMPLATES,
            count=200,
            task_name="instruction_following_positive",
            label_overrides={"instruction_following": 1},
            start_index=600,
        )
    )
    rows.extend(
        _make_rows(
            IF_HARD_NEGATIVE_TEMPLATES,
            count=200,
            task_name="instruction_following_hard_negative",
            label_overrides={},
            start_index=800,
        )
    )

    augmentation = pd.DataFrame(rows)
    augmented_train = pd.concat([train, augmentation], ignore_index=True)
    augmented_train = augmented_train.sample(frac=1.0, random_state=args.seed).reset_index(drop=True)

    augmented_train.to_parquet(out_dir / "dataA_train.parquet", index=False)
    shutil.copy2(source_dir / "dataA_valid.parquet", out_dir / "dataA_valid.parquet")
    shutil.copy2(source_dir / "dataA_test.parquet", out_dir / "dataA_test.parquet")

    stats = {
        "source_dir": str(source_dir),
        "out_dir": str(out_dir),
        "original_train_rows": int(len(train)),
        "augmentation_rows": int(len(augmentation)),
        "augmented_train_rows": int(len(augmented_train)),
        "valid_rows": int(len(valid)),
        "test_rows": int(len(test)),
        "agents_positive_rows": 300,
        "agents_hard_negative_rows": 300,
        "instruction_following_positive_rows": 200,
        "instruction_following_hard_negative_rows": 200,
        "seed": args.seed,
        "evaluation_policy": "valid and test are copied unchanged from external_reviewed",
    }
    (out_dir / "remediation_stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
