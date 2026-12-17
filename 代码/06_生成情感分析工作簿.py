# -*- coding: utf-8 -*-
r"""
第 6 步：把情感分析结果整理成一个便于查看的 Excel，并生成简要报告。

输入：
    数据结果\对话_情感分布_v1.csv
    数据结果\情感汇总_人物提及级_v1.csv
    数据结果\人物情感_对比_v1.csv
    数据结果\人物情感_小说_前20_v1.csv
    数据结果\人物情感_动画_前20_v1.csv
    数据结果\小说_对白情感_v1.csv
    数据结果\动画_字幕情感_v1.csv
输出：
    数据结果\情感分析_对比_v1.xlsx
    数据结果\情感分析_报告_v1.txt

注意：
    情感标签来自模型预测，不是人工标注。
    人物情感表示“与人物共现的对话情感”，不是人物自己的情绪。
"""

import csv
from collections import Counter
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "数据结果"

DISTRIBUTION = DATA_DIR / "对话_情感分布_v1.csv"
MENTION_DISTRIBUTION = DATA_DIR / "情感汇总_人物提及级_v1.csv"
CHARACTER_COMPARE = DATA_DIR / "人物情感_对比_v1.csv"
NOVEL_TOP = DATA_DIR / "人物情感_小说_前20_v1.csv"
ANIME_TOP = DATA_DIR / "人物情感_动画_前20_v1.csv"
NOVEL_SENTIMENT = DATA_DIR / "小说_对白情感_v1.csv"
ANIME_SENTIMENT = DATA_DIR / "动画_字幕情感_v1.csv"
VALIDATION_SUMMARY = PROJECT_DIR / "人工核对" / "情感人工核对_汇总_v1.csv"
VALIDATION_CONFUSION = PROJECT_DIR / "人工核对" / "情感人工核对_混淆矩阵_v1.csv"

OUT_XLSX = DATA_DIR / "情感分析_对比_v1.xlsx"
OUT_REPORT = DATA_DIR / "情感分析_报告_v1.txt"

MODEL_NAME = "lxyuan/distilbert-base-multilingual-cased-sentiments-student"
MODEL_REVISION = "cf991100d706c13c0a080c097134c05b7f436c45"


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
    validation_summary = (
        read_csv(VALIDATION_SUMMARY) if VALIDATION_SUMMARY.exists() else []
    )
    validation_confusion = (
        read_csv(VALIDATION_CONFUSION) if VALIDATION_CONFUSION.exists() else []
    )

    # 对话单位层面的分布。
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

    # 人物提及层面的分布。
    mention_lookup = {
        (row["来源"], row["情感标签"]): row
        for row in mention_distribution
    }
    novel_mention_pos = float(mention_lookup[("小说", "正面")]["占比"])
    novel_mention_neg = float(mention_lookup[("小说", "负面")]["占比"])
    anime_mention_pos = float(mention_lookup[("动画", "正面")]["占比"])
    anime_mention_neg = float(mention_lookup[("动画", "负面")]["占比"])

    hanli = next(
        row for row in character_compare if row["人物"] == "韩立"
    )
    top_negative_anime = sorted(
        anime_top,
        key=lambda row: (-float(row["负面占比"]), row["人物"]),
    )[:8]

    low_novel = sum(
        row["是否低置信度"] == "是" for row in novel_sentiment
    )
    low_anime = sum(
        row["是否低置信度"] == "是" for row in anime_sentiment
    )

    report_lines = [
        "《凡人修仙传》小说—动画对话情感分析报告（v1）",
        "",
        "一、模型和单位",
        f"模型：{MODEL_NAME}",
        f"模型版本：{MODEL_REVISION}",
        "标签：正面 / 中性 / 负面",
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
        "三、韩立相关对话情感",
        f"- 小说：正面 {pct(hanli['小说正面占比'])}，负面 {pct(hanli['小说负面占比'])}，平均极性 {hanli['小说平均极性分']}",
        f"- 动画：正面 {pct(hanli['动画正面占比'])}，负面 {pct(hanli['动画负面占比'])}，平均极性 {hanli['动画平均极性分']}",
        f"- 正面占比变化：{float(hanli['正面占比变化']):+.2f} 个百分点；"
        f"负面占比变化：{float(hanli['负面占比变化']):+.2f} 个百分点",
        "",
        "四、前20人物中负面关联较高的动画人物",
    ]
    for row in top_negative_anime:
        report_lines.append(
            f"- {row['人物']}：负面 {pct(row['负面占比'])}，正面 {pct(row['正面占比'])}，"
            f"提及 {row['情感关联提及次数']} 次"
        )

    report_lines += [
        "",
        "五、置信度提醒",
        f"- 小说低置信度（<0.60）：{low_novel}/{len(novel_sentiment)}",
        f"- 动画低置信度（<0.60）：{low_anime}/{len(anime_sentiment)}",
        "",
    ]

    if validation_summary:
        overall = next(
            (row for row in validation_summary if row["分组维度"] == "总体"),
            None,
        )
        low_row = next(
            (row for row in validation_summary
             if row["分组维度"] == "置信度" and row["分组"] == "低"),
            None,
        )
        high_row = next(
            (row for row in validation_summary
             if row["分组维度"] == "置信度" and row["分组"] == "高"),
            None,
        )
        report_lines += [
            "六、人工核对结果",
            f"- 人工核对样本数：{overall['样本数'] if overall else ''}",
            f"- 样本可判定一致率：{overall['样本可判定一致率'] if overall else ''}%",
            f"- 加权可判定一致率：{overall['加权可判定一致率'] if overall else ''}%",
        ]
        if low_row and high_row:
            report_lines += [
                f"- 低置信度可判定一致率：{low_row['样本可判定一致率']}%",
                f"- 高置信度可判定一致率：{high_row['样本可判定一致率']}%",
            ]
        weighted = float(overall["加权可判定一致率"]) if overall else 0.0
        if weighted < 60:
            verdict = "偏低，当前情感结果只能作为探索性参考，不宜直接作为正式结论。"
        elif weighted < 80:
            verdict = "中等，可用于初步分析，但正式结论前仍建议扩大人工核对样本。"
        else:
            verdict = "较高，但仍应注意模型领域差异和动画字幕片段化问题。"
        report_lines.append(f"- 判断：加权一致率{verdict}")
        report_lines.append("")

    report_lines += [
        "七、限制",
        "1. 这是模型预测，不是人工标注；",
        "2. 模型训练领域与修仙动画/小说对话不完全一致；",
        "3. 动画字幕存在片段化，当前用上下文窗口缓解；",
        "4. “某人物情感”只表示与该人物共现的对话情感，不代表人物真实情绪，也不代表说话人情绪；",
        "5. 对话单位层面和人物提及层面的结论可能不同，不能混用。",
    ]
    OUT_REPORT.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    workbook = Workbook()
    workbook.remove(workbook.active)
    add_text_sheet(workbook, "说明", report_lines)
    add_table_sheet(workbook, "对话情感分布", distribution)
    add_table_sheet(workbook, "人物提及级情感分布", mention_distribution)
    add_table_sheet(workbook, "小说_前20人物情感", novel_top)
    add_table_sheet(workbook, "动画_前20人物情感", anime_top)
    add_table_sheet(workbook, "人物情感_对比", character_compare)
    add_table_sheet(workbook, "小说_对白情感", novel_sentiment)
    add_table_sheet(workbook, "动画_字幕情感", anime_sentiment)
    if validation_summary:
        add_table_sheet(workbook, "人工核对_汇总", validation_summary)
    if validation_confusion:
        add_table_sheet(workbook, "人工核对_混淆矩阵", validation_confusion)
    workbook.save(OUT_XLSX)

    print(f"已写入：{OUT_XLSX}")
    print(f"已写入：{OUT_REPORT}")


if __name__ == "__main__":
    main()
