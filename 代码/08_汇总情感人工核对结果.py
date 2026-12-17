# -*- coding: utf-8 -*-
r"""
第 8 步：读取人工填写后的情感核对样本，计算模型与人工的一致率。

输入：
    人工核对\情感人工核对_样本_v1.csv
    人工核对\情感人工核对_答案_v1.csv
    数据结果\小说_对白情感_v1.csv
    数据结果\动画_字幕情感_v1.csv
输出：
    人工核对\情感人工核对_汇总_v1.csv
    人工核对\情感人工核对_混淆矩阵_v1.csv
    人工核对\情感人工核对_结果_v1.txt

说明：
    抽样按“来源 × 预测标签 × 高低置信度”分层，每层 5 条，
    因此不能把 60 条直接当作原始语料的比例。
    本脚本同时给出：
        - 样本中的可判定一致率；
        - 按各层原始数量加权的可判定一致率。
"""

import csv
from collections import Counter, defaultdict
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "数据结果"
CHECK_DIR = PROJECT_DIR / "人工核对"

SAMPLE_CSV = CHECK_DIR / "情感人工核对_样本_v1.csv"
ANSWER_CSV = CHECK_DIR / "情感人工核对_答案_v1.csv"
NOVEL_SENTIMENT = DATA_DIR / "小说_对白情感_v1.csv"
ANIME_SENTIMENT = DATA_DIR / "动画_字幕情感_v1.csv"

OUT_SUMMARY = CHECK_DIR / "情感人工核对_汇总_v1.csv"
OUT_CONFUSION = CHECK_DIR / "情感人工核对_混淆矩阵_v1.csv"
OUT_REPORT = CHECK_DIR / "情感人工核对_结果_v1.txt"

ALLOWED = ["正面", "中性", "负面", "仍无法判断"]
MANUAL_MAP = {
    "1": "正面", "1.0": "正面", "+1": "正面", "正面": "正面",
    "0": "中性", "0.0": "中性", "中性": "中性",
    "-1": "负面", "-1.0": "负面", "－1": "负面", "负面": "负面",
    "?": "仍无法判断", "X": "仍无法判断", "x": "仍无法判断",
    "无法判断": "仍无法判断", "仍无法判断": "仍无法判断",
}
LABELS = ["正面", "中性", "负面"]


def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def population_counts(rows):
    """统计每个来源、预测标签、高低置信度层的总体数量。"""
    counts = Counter()
    for row in rows:
        source = "小说" if "对白编号" in row else "动画"
        confidence_group = "低" if row["是否低置信度"] == "是" else "高"
        counts[(source, row["情感标签"], confidence_group)] += 1
    return counts


def aggregate(records, group_name):
    """对一组样本计算一致率。"""
    total = len(records)
    correct = sum(
        row["人工情感"] == row["模型预测标签"]
        and row["人工情感"] != "仍无法判断"
        for row in records
    )
    unknown = sum(row["人工情感"] == "仍无法判断" for row in records)
    incorrect = total - correct - unknown
    decidable = correct + incorrect
    weight_all = sum(row["权重"] for row in records)
    weight_decidable = sum(
        row["权重"] for row in records if row["人工情感"] != "仍无法判断"
    )
    weight_correct = sum(
        row["权重"] for row in records
        if row["人工情感"] == row["模型预测标签"]
        and row["人工情感"] != "仍无法判断"
    )
    return {
        "分组维度": group_name,
        "分组": "",
        "样本数": total,
        "可判定样本数": decidable,
        "一致数": correct,
        "不一致数": incorrect,
        "仍无法判断数": unknown,
        "样本可判定一致率": round(correct / decidable * 100, 2) if decidable else "",
        "加权可判定一致率": (
            round(weight_correct / weight_decidable * 100, 2)
            if weight_decidable else ""
        ),
        "加权无法判断率": round(
            sum(row["权重"] for row in records
                if row["人工情感"] == "仍无法判断") / weight_all * 100, 2
        ) if weight_all else "",
    }


def main():
    for path in (SAMPLE_CSV, ANSWER_CSV, NOVEL_SENTIMENT, ANIME_SENTIMENT):
        if not path.exists():
            raise FileNotFoundError(f"找不到输入文件：{path}")

    sample_rows = read_csv(SAMPLE_CSV)
    answer_rows = read_csv(ANSWER_CSV)
    answer_by_id = {row["抽样编号"]: row for row in answer_rows}

    missing = [
        row["抽样编号"] for row in sample_rows
        if not row.get("人工情感", "").strip()
    ]
    invalid = [
        f"{row['抽样编号']}:{row.get('人工情感', '')}"
        for row in sample_rows
        if row.get("人工情感", "").strip()
        and row.get("人工情感", "").strip() not in MANUAL_MAP
    ]
    if missing or invalid:
        print(f"还有 {len(missing)} 条没有填写人工情感：")
        print(", ".join(missing[:20]))
        if invalid:
            print("存在非法取值：", ", ".join(invalid[:20]))
        print("请填写后再运行本脚本。")
        return

    # 原始总体分层数量
    population = Counter()
    population.update(
        population_counts(read_csv(NOVEL_SENTIMENT))
    )
    population.update(
        population_counts(read_csv(ANIME_SENTIMENT))
    )

    # 样本分层数量
    sample_counts = Counter(
        (
            row["来源"],
            row["模型预测标签"],
            "低" if row["是否低置信度"] == "是" else "高",
        )
        for row in answer_rows
    )

    records = []
    for row in sample_rows:
        sample_id = row["抽样编号"]
        answer = answer_by_id[sample_id]
        manual = MANUAL_MAP[row["人工情感"].strip()]
        stratum = (
            answer["来源"],
            answer["模型预测标签"],
            "低" if answer["是否低置信度"] == "是" else "高",
        )
        weight = population.get(stratum, 0) / sample_counts[stratum]
        records.append({
            "抽样编号": sample_id,
            "来源": answer["来源"],
            "模型预测标签": answer["模型预测标签"],
            "是否低置信度": answer["是否低置信度"],
            "人工情感": manual,
            "权重": weight,
        })

    # 分组统计
    summaries = []
    summaries.append(aggregate(records, "总体"))
    for source in ("小说", "动画"):
        row = aggregate([record for record in records if record["来源"] == source], "来源")
        row["分组"] = source
        summaries.append(row)
    for label in LABELS:
        row = aggregate(
            [record for record in records if record["模型预测标签"] == label],
            "预测情感",
        )
        row["分组"] = label
        summaries.append(row)
    for confidence_group in ("低", "高"):
        row = aggregate(
            [record for record in records
             if ("低" if record["是否低置信度"] == "是" else "高") == confidence_group],
            "置信度",
        )
        row["分组"] = confidence_group
        summaries.append(row)
    for source in ("小说", "动画"):
        for label in LABELS:
            row = aggregate(
                [record for record in records
                 if record["来源"] == source and record["模型预测标签"] == label],
                "来源×预测情感",
            )
            row["分组"] = f"{source}/{label}"
            summaries.append(row)

    summary_fields = [
        "分组维度", "分组", "样本数", "可判定样本数", "一致数", "不一致数",
        "仍无法判断数", "样本可判定一致率", "加权可判定一致率", "加权无法判断率",
    ]
    write_csv(OUT_SUMMARY, summary_fields, summaries)

    # 混淆矩阵
    confusion = Counter()
    for record in records:
        confusion[(record["模型预测标签"], record["人工情感"])] += 1
    confusion_rows = []
    for predicted in LABELS + ["仍无法判断"]:
        row = {"模型预测": predicted}
        for manual in LABELS + ["仍无法判断"]:
            row[manual] = confusion.get((predicted, manual), 0)
        confusion_rows.append(row)
    write_csv(
        OUT_CONFUSION,
        ["模型预测", "正面", "中性", "负面", "仍无法判断"],
        confusion_rows,
    )

    overall = summaries[0]
    report = [
        "情感人工核对结果（v1）",
        "",
        f"样本总数：{overall['样本数']}",
        f"可判定样本数：{overall['可判定样本数']}",
        f"仍无法判断：{overall['仍无法判断数']}",
        f"样本可判定一致率：{overall['样本可判定一致率']}%",
        f"加权可判定一致率：{overall['加权可判定一致率']}%",
        "",
        "按置信度：",
    ]
    for row in summaries:
        if row["分组维度"] == "置信度":
            report.append(
                f"- {row['分组']}置信度：样本可判定一致率 {row['样本可判定一致率']}%，"
                f"加权可判定一致率 {row['加权可判定一致率']}%"
            )
    report += [
        "",
        "按来源和预测情感：",
    ]
    for row in summaries:
        if row["分组维度"] == "来源×预测情感":
            report.append(
                f"- {row['分组']}：样本可判定一致率 {row['样本可判定一致率']}%，"
                f"加权可判定一致率 {row['加权可判定一致率']}%"
            )
    report += [
        "",
        "说明：",
        "0. 人工情感支持数字 1（正面）、0（中性）、-1（负面）和中文字段；",
        "   无法判断可写 ?、X 或“仍无法判断”。",
        "1. 样本是分层抽样，不能把 60 条简单混在一起当作总体比例；",
        "2. “加权可判定一致率”按各分层的原始数量加权，更接近总体估计；",
        "3. “仍无法判断”不计入一致率分母，但单独统计无法判断比例；",
        "4. 样本只用于估计模型表现，不等同于全量人工标注。",
    ]
    OUT_REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")

    print(f"已写入：{OUT_SUMMARY}")
    print(f"已写入：{OUT_CONFUSION}")
    print(f"已写入：{OUT_REPORT}")
    print(f"样本可判定一致率：{overall['样本可判定一致率']}%")
    print(f"加权可判定一致率：{overall['加权可判定一致率']}%")


if __name__ == "__main__":
    main()
