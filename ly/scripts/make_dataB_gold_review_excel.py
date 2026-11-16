"""Create an Excel review workbook for Data B gold review."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


REVIEW_COLUMNS = [
    "reviewer_should_split",
    "reviewer_task_count",
    "reviewer_boundaries",
    "reviewer_dependency_mode",
    "reviewer_global_constraints",
    "reviewer_comment",
    "review_decision",
    "review_status",
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", default="ly/data/annotations/dataB_gold_review_80.csv")
    parser.add_argument("--out", default="ly/data/annotations/dataB_gold_review_80.xlsx")
    args = parser.parse_args()

    frame = pd.read_csv(args.csv).fillna("")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(args.out, engine="openpyxl") as writer:
        frame.to_excel(writer, index=False, sheet_name="review")

        workbook = writer.book
        worksheet = writer.sheets["review"]
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions

        header_fill = PatternFill("solid", fgColor="1F4E78")
        header_font = Font(color="FFFFFF", bold=True)
        review_fill = PatternFill("solid", fgColor="FFF2CC")
        current_fill = PatternFill("solid", fgColor="E2F0D9")

        for cell in worksheet[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")

        headers = {cell.value: cell.column for cell in worksheet[1]}
        for column_name in REVIEW_COLUMNS:
            column_index = headers[column_name]
            for row in range(2, worksheet.max_row + 1):
                worksheet.cell(row=row, column=column_index).fill = review_fill

        for column_name in (
            "current_should_split",
            "current_task_count",
            "current_boundaries",
            "current_dependency_mode",
            "current_global_constraints",
        ):
            column_index = headers[column_name]
            for row in range(2, worksheet.max_row + 1):
                worksheet.cell(row=row, column=column_index).fill = current_fill

        column_widths = {
            "review_id": 12,
            "sample_id": 24,
            "family": 22,
            "original_split": 14,
            "prompt": 80,
            "current_should_split": 18,
            "current_task_count": 18,
            "current_boundaries": 24,
            "current_dependency_mode": 22,
            "current_global_constraints": 26,
            "reviewer_should_split": 20,
            "reviewer_task_count": 20,
            "reviewer_boundaries": 24,
            "reviewer_dependency_mode": 24,
            "reviewer_global_constraints": 28,
            "reviewer_comment": 40,
            "review_decision": 16,
            "review_status": 14,
        }
        for name, width in column_widths.items():
            worksheet.column_dimensions[get_column_letter(headers[name])].width = width

        for row in range(2, worksheet.max_row + 1):
            worksheet.cell(row=row, column=headers["prompt"]).alignment = Alignment(
                vertical="top", wrap_text=True
            )
            worksheet.row_dimensions[row].height = 42

        instructions = workbook.create_sheet("instructions")
        instructions.column_dimensions["A"].width = 120
        instructions["A1"] = "Data B 人工复核指南"
        instructions["A1"].font = Font(bold=True, size=14)
        instructions["A3"] = "只填黄色列。绿色列是当前 silver 标签，仅供参考。"
        instructions["A4"] = "reviewer_should_split：0=不拆，1=拆"
        instructions["A5"] = "reviewer_task_count：Direct=1，Split=2/3/4"
        instructions["A6"] = "reviewer_boundaries：多个用 | 分隔，Direct 留空"
        instructions["A7"] = "reviewer_dependency_mode：none / sequential / parallel"
        instructions["A8"] = "reviewer_global_constraints：语言、字数、格式等全局约束，不是子任务"
        instructions["A9"] = "review_decision：confirm 或 change"
        instructions["A10"] = "review_status：完成后改为 gold"
        instructions["A12"] = "判断原则：多个独立目标才拆；连接词只是解释对象时不拆；全局约束不拆成子任务。"
        instructions["A13"] = "完成后把这个 Excel 发回给 Codex，我会校验并合并成 gold 数据集。"

    print(f"saved -> {args.out}")


if __name__ == "__main__":
    main()
