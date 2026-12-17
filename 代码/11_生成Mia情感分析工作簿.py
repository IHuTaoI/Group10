# -*- coding: utf-8 -*-
r"""
第 11 步：把 Mia 版情感分析整理成 Excel 工作簿和报告。

输入：
    数据结果\对话_情感分布_Mia_v1.csv
    数据结果\情感汇总_Mia_人物提及级_v1.csv
    数据结果\人物情感_Mia_对比_v1.csv
    数据结果\人物情感_Mia_小说_前20_v1.csv
    数据结果\人物情感_Mia_动画_前20_v1.csv
    数据结果\小说_对白情感_Mia_v1.csv
    数据结果\动画_字幕情感_Mia_v1.csv
    人工核对\情感人工核对_Mia_汇总_v1.csv
    人工核对\情感人工核对_Mia_混淆矩阵_v1.csv
输出：
    数据结果\情感分析_对比_Mia_v1.xlsx
    数据结果\情感分析_报告_Mia_v1.txt

说明：
    Mia 模型在旧 60 条人工样本上的一致率为 73.33%，比 lxyuan 的 48.33% 高；
    但那 60 条样本最初按旧模型分层，因此正式结论仍需新的验证样本。
"""

import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "数据结果"
CHECK_DIR = PROJECT_DIR / "人工核对"

DISTRIBUTION = DATA_DIR / "对话_情感分布_Mia_v1.csv"
MENTION_DISTRIBUTION = DATA_DIR / "情感汇总_Mia_人物提及级_v1.csv"
CHARACTER_COMPARE = DATA_DIR / "人物情感_Mia_对比_v1.csv"
NOVEL_TOP = DATA_DIR / "人物情感_Mia_小说_前20_v1.csv"
ANIME_TOP = DATA_DIR / "人物情感_Mia_动画_前20_v1.csv"
NOVEL_SENTIMENT = DATA_DIR / "小说_对白情感_Mia_v1.csv"
ANIME_SENTIMENT = DATA_DIR / "动画_字幕情感_Mia_v1.csv"
VALIDATION_SUMMARY = CHECK_DIR / "情感人工核对_Mia_汇总_v1.csv"
VALIDATION_CONFUSION = CHECK_DIR / "情感人工核对_Mia_混淆矩阵_v1.csv"
OLD_DISTRIBUTION = DATA_DIR / "对话_情感分布_v1.csv"

OUT_XLSX = DATA_DIR / "情感分析_对比_Mia_v1.xlsx"
OUT_REPORT = DATA_DIR / "情感分析_报告_Mia_v1.txt"

MODEL_REVISION = "0b72bd052a383e62e6558221e2d1ae7925a62b10"


def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def add_table_sheet(workbook, title, rows):
    sheet = workbook.create_sheet(title=title)
    if not rows:
        sheet["A1"] = "暂无数据"
        return sheet
    fields = list(rows[0].keys())
    fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(color="FFFFFF", bold=True)
    for column_index, field in enumerate(fields, start=1):
        cell = sheet.cell(row=1, column=column_index, value=field)
        cell.fill = fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for row_index, row in enumerate(rows, start=2):
        for column_index, field in enumerate(fields, start=1):
            sheet.cell(row=row_index, column=column_index, value=row.get(field, ""))
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for column_index, field in enumerate(fields, start=1):
        width = max(len(str(field)), max(len(str(row.get(field, ""))) for row in rows))
        sheet.column_dimensions[get_column_letter(column_index)].width = min(
            width * 1.25 + 2, 45
        )
    return sheet


def add_text_sheet(workbook, title, lines):
    sheet = workbook.create_sheet(title=title)
    for row_index, line in enumerate(lines, start=1):
        sheet.cell(row=row_index, column=1, value=line)
    sheet.column_dimensions["A"].width = 120
    sheet.sheet_view.showGridLines = False
    return sheet


def pct(value):
    return f"{float(value):.2f}%"


def main():
    required = [
        DISTRIBUTION, MENTION_DISTRIBUTION, CHARACTER_COMPARE,
        NOVEL_TOP, ANIME_TOP, NOVEL_SENTIMENT, ANIME_SENTIMENT,
        VALIDATION_SUMMARY, VALIDATION_CONFUSION,
    ]
    for path in required:
        if not path.exists():
            raise FileNotFoundError(f"找不到输入文件：{path}")

    distribution = read_csv(DISTRIBUTION)
    mention_distribution = read_csv(MENTION_DISTRIBUTION)
    character_compare = read_csv(CHARACTER_COMPARE)
    novel_top = read_csv(NOVEL_TOP)
    anime_top = read_csv(ANIME_TOP)
    novel_sentiment = read_csv(NOVEL_SENTIMENT)
    anime_sentiment = read_csv(ANIME_SENTIMENT)
    validation_summary = read_csv(VALIDATION_SUMMARY)
    validation_confusion = read_csv(VALIDATION_CONFUSION)
    old_distribution = (
        read_csv(OLD_DISTRIBUTION) if OLD_DISTRIBUTION.exists() else []
    )

    lookup = {
        (row["来源"], row["情感标签"]): row
        for row in distribution
    }
    novel_unit_pos = float(lookup[("小说", "正面")]["占比"])
    novel_unit_neu = float(lookup[("小说", "中性")]["占比"])
    novel_unit_neg = float(lookup[("小说", "负面")]["占比"])
    anime_unit_pos = float(lookup[("动画", "正面")]["占比"])
    anime_unit_neu = float(lookup[("动画", "中性")]["占比"])
    anime_unit_neg = float(lookup[("动画", "负面")]["占比"])

    mention_lookup = {
        (row["来源"], row["情感标签"]): row
        for row in mention_distribution
    }
    novel_mention_pos = float(mention_lookup[("小说", "正面")]["占比"])
    novel_mention_neg = float(mention_lookup[("小说", "负面")]["占比"])
    anime_mention_pos = float(mention_lookup[("动画", "正面")]["占比"])
    anime_mention_neg = float(mention_lookup[("动画", "负面")]["占比"])

    hanli = next(row for row in character_compare if row["人物"] == "韩立")
    top_negative_anime = sorted(
        anime_top,
        key=lambda row: (-float(row["负面占比"]), row["人物"]),
    )[:8]

    overall = next(
        (row for row in validation_summary if row["分组维度"] == "总体"),
        None,
    )
    low_row = next(
        (row for row in validation_summary
         if row["分组维度"] == "Mia置信度" and row["分组"] == "低"),
        None,
    )
    high_row = next(
        (row for row in validation_summary
         if row["分组维度"] == "Mia置信度" and row["分组"] == "高"),
        None,
    )

    report_lines = [
        "《凡人修仙传》小说—动画对话情感分析报告（Mia 版，v1）",
        "",
        "一、模型和单位",
        "模型：leafiy/mia-decider-2b",
        f"模型版本：{MODEL_REVISION}",
        "标签：负面 / 中性 / 正面",
        "推理设备：NVIDIA GeForce RTX 5080 Laptop GPU（CUDA）",
        "小说：一条引号对白一个单位。",
        "动画：一条字幕一个单位，输入使用同集前后各 2 条字幕作为上下文；",
        "      不使用时间，也不使用小说。",
        "人物提及情感：一个人物提及继承所在对话单位的情感标签。",
        "",
        "二、总体情感分布",
        "对话单位层级：",
        f"- 小说：正面 {novel_unit_pos:.2f}%，中性 {novel_unit_neu:.2f}%，负面 {novel_unit_neg:.2f}%",
        f"- 动画：正面 {anime_unit_pos:.2f}%，中性 {anime_unit_neu:.2f}%，负面 {anime_unit_neg:.2f}%",
        "人物提及层级：",
        f"- 小说：正面 {novel_mention_pos:.2f}%，负面 {novel_mention_neg:.2f}%",
        f"- 动画：正面 {anime_mention_pos:.2f}%，负面 {anime_mention_neg:.2f}%",
        "",
        "三、人物情感",
        f"- 韩立相关：小说正面 {pct(hanli['小说正面占比'])}，负面 {pct(hanli['小说负面占比'])}；"
        f"动画正面 {pct(hanli['动画正面占比'])}，负面 {pct(hanli['动画负面占比'])}",
        "- 动画前20人物中负面关联较高的：",
    ]
    for row in top_negative_anime:
        report_lines.append(
            f"  {row['人物']}：负面 {pct(row['负面占比'])}，"
            f"正面 {pct(row['正面占比'])}，提及 {row['情感关联提及次数']} 次"
        )

    report_lines += [
        "",
        "四、旧模型与 Mia 的差异",
    ]
    if old_distribution:
        old_lookup = {
            (row["来源"], row["情感标签"]): row
            for row in old_distribution
        }
        report_lines.append(
            f"- 旧模型 lxyuan：小说正面 {float(old_lookup[('小说','正面')]['占比']):.2f}%，"
            f"负面 {float(old_lookup[('小说','负面')]['占比']):.2f}%；"
            f"动画正面 {float(old_lookup[('动画','正面')]['占比']):.2f}%，"
            f"负面 {float(old_lookup[('动画','负面')]['占比']):.2f}%"
        )
    report_lines.append(
        f"- Mia：小说正面 {novel_unit_pos:.2f}%，负面 {novel_unit_neg:.2f}%；"
        f"动画正面 {anime_unit_pos:.2f}%，负面 {anime_unit_neg:.2f}%"
    )
    report_lines.append(
        "- 两套模型对中性/正面/负面的比例差异很大，说明情感结论对模型选择敏感。"
    )

    report_lines += [
        "",
        "五、Mia 在旧 60 条人工样本上的核对",
        f"- 样本数：{overall['样本数'] if overall else ''}",
        f"- Mia 一致率：{overall['一致率'] if overall else ''}%",
        "- 旧模型 lxyuan 在同一批样本上为 48.33%",
    ]
    if low_row and high_row:
        report_lines += [
            f"- Mia 低置信度一致率：{low_row['一致率']}%",
            f"- Mia 高置信度一致率：{high_row['一致率']}%",
        ]
    report_lines += [
        "",
        "六、限制",
        "1. 这 60 条样本最初按旧模型预测分层，不是 Mia 的独立验证集；",
        "2. Mia 在正面/负面人工标签上的召回偏低，仍会明显偏向中性；",
        "3. 模型输出不是人工标注；",
        "4. 动画字幕存在片段化，当前用上下文窗口缓解；",
        "5. “某人物情感”只表示与该人物共现的对话情感，不代表人物真实情绪。",
    ]
    OUT_REPORT.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    workbook = Workbook()
    workbook.remove(workbook.active)
    add_text_sheet(workbook, "说明", report_lines)
    add_table_sheet(workbook, "对话情感分布_Mia", distribution)
    add_table_sheet(workbook, "人物提及级情感_Mia", mention_distribution)
    add_table_sheet(workbook, "小说_前20人物情感", novel_top)
    add_table_sheet(workbook, "动画_前20人物情感", anime_top)
    add_table_sheet(workbook, "人物情感_对比_Mia", character_compare)
    add_table_sheet(workbook, "小说_对白情感_Mia", novel_sentiment)
    add_table_sheet(workbook, "动画_字幕情感_Mia", anime_sentiment)
    add_table_sheet(workbook, "人工核对_Mia汇总", validation_summary)
    add_table_sheet(workbook, "人工核对_Mia混淆矩阵", validation_confusion)
    workbook.save(OUT_XLSX)

    print(f"已写入：{OUT_XLSX}")
    print(f"已写入：{OUT_REPORT}")


if __name__ == "__main__":
    main()
