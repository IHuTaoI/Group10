# -*- coding: utf-8 -*-
r"""
第 12 步：用已有的 60 条人工标签核对 Mia 模型。

输入：
    人工核对\情感人工核对_样本_v1.csv
    人工核对\情感人工核对_答案_v1.csv
    数据结果\小说_对白情感_Mia_v1.csv
    数据结果\动画_字幕情感_Mia_v1.csv
输出：
    人工核对\情感人工核对_Mia_明细_v1.csv
    人工核对\情感人工核对_Mia_汇总_v1.csv
    人工核对\情感人工核对_Mia_混淆矩阵_v1.csv
    人工核对\情感人工核对_Mia_结果_v1.txt

重要说明：
    这 60 条样本最初是按旧模型 lxyuan 的预测标签和置信度分层的，
    所以只能是 Mia 的“旧样本复核”，不能当作全新的独立验证集。
    若要把 Mia 作为最终模型，仍应重新抽取一批新样本复核。
"""

import csv
from collections import Counter
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
CHECK_DIR = PROJECT_DIR / "人工核对"
DATA_DIR = PROJECT_DIR / "数据结果"

SAMPLE_CSV = CHECK_DIR / "情感人工核对_样本_v1.csv"
ANSWER_CSV = CHECK_DIR / "情感人工核对_答案_v1.csv"
NOVEL_SENTIMENT = DATA_DIR / "小说_对白情感_Mia_v1.csv"
ANIME_SENTIMENT = DATA_DIR / "动画_字幕情感_Mia_v1.csv"

OUT_DETAIL = CHECK_DIR / "情感人工核对_Mia_明细_v1.csv"
OUT_SUMMARY = CHECK_DIR / "情感人工核对_Mia_汇总_v1.csv"
OUT_CONFUSION = CHECK_DIR / "情感人工核对_Mia_混淆矩阵_v1.csv"
OUT_REPORT = CHECK_DIR / "情感人工核对_Mia_结果_v1.txt"

LABELS = ["正面", "中性", "负面"]
MANUAL_MAP = {
    "1": "正面", "1.0": "正面", "+1": "正面", "正面": "正面",
    "0": "中性", "0.0": "中性", "中性": "中性",
    "-1": "负面", "-1.0": "负面", "－1": "负面", "负面": "负面",
    "?": "仍无法判断", "X": "仍无法判断", "x": "仍无法判断",
    "无法判断": "仍无法判断", "仍无法判断": "仍无法判断",
}


def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def aggregate(records, dimension, group):
    total = len(records)
    correct = sum(row["一致"] == "是" for row in records)
    return {
        "分组维度": dimension,
        "分组": group,
        "样本数": total,
        "一致数": correct,
        "不一致数": total - correct,
        "一致率": round(correct / total * 100, 2) if total else "",
    }


def main():
    for path in (SAMPLE_CSV, ANSWER_CSV, NOVEL_SENTIMENT, ANIME_SENTIMENT):
        if not path.exists():
            raise FileNotFoundError(f"找不到输入文件：{path}")

    sample_rows = read_csv(SAMPLE_CSV)
    answer_by_id = {row["抽样编号"]: row for row in read_csv(ANSWER_CSV)}
    novel_lookup = {
        row["对白编号"]: row for row in read_csv(NOVEL_SENTIMENT)
    }
    anime_lookup = {
        row["字幕编号"]: row for row in read_csv(ANIME_SENTIMENT)
    }

    records = []
    missing = []
    for row in sample_rows:
        sample_id = row["抽样编号"]
        source = row["来源"]
        unit_id = row["单位编号"]
        manual_raw = row["人工情感"].strip()
        manual = MANUAL_MAP.get(manual_raw, manual_raw)
        prediction = (novel_lookup if source == "小说" else anime_lookup).get(unit_id)
        if prediction is None:
            missing.append((sample_id, source, unit_id))
            continue
        old_prediction = answer_by_id[sample_id]["模型预测标签"]
        records.append({
            "抽样编号": sample_id,
            "来源": source,
            "单位编号": unit_id,
            "人工情感": manual,
            "旧模型预测": old_prediction,
            "Mia预测": prediction["情感标签"],
            "Mia置信度": prediction["置信度"],
            "Mia是否低置信度": prediction["是否低置信度"],
            "一致": "是" if manual == prediction["情感标签"] else "否",
        })
    if missing:
        raise ValueError(f"有 {len(missing)} 条样本找不到 Mia 情感结果：{missing[:5]}")

    write_csv(
        OUT_DETAIL,
        [
            "抽样编号", "来源", "单位编号", "人工情感",
            "旧模型预测", "Mia预测", "Mia置信度", "Mia是否低置信度", "一致",
        ],
        records,
    )

    mias = [row for row in records if row["人工情感"] != "仍无法判断"]
    summaries = [aggregate(mias, "总体", "全部")]
    for source in ("小说", "动画"):
        summaries.append(aggregate(
            [row for row in mias if row["来源"] == source], "来源", source
        ))
    for label in LABELS:
        summaries.append(aggregate(
            [row for row in mias if row["人工情感"] == label], "人工情感", label
        ))
    for confidence_group in ("低", "高"):
        summaries.append(aggregate(
            [row for row in mias
             if ("低" if row["Mia是否低置信度"] == "是" else "高") == confidence_group],
            "Mia置信度",
            confidence_group,
        ))
    write_csv(
        OUT_SUMMARY,
        ["分组维度", "分组", "样本数", "一致数", "不一致数", "一致率"],
        summaries,
    )

    confusion = Counter(
        (row["Mia预测"], row["人工情感"]) for row in records
    )
    confusion_rows = []
    for predicted in LABELS:
        confusion_rows.append({
            "Mia预测": predicted,
            **{
                manual: confusion.get((predicted, manual), 0)
                for manual in LABELS
            },
        })
    write_csv(
        OUT_CONFUSION,
        ["Mia预测", "正面", "中性", "负面"],
        confusion_rows,
    )

    overall = summaries[0]
    old_accuracy = sum(
        row["旧模型预测"] == row["人工情感"] for row in mias
    ) / len(mias) * 100 if mias else 0
    report = [
        "Mia 情感模型旧样本核对结果（v1）",
        "",
        f"样本数：{overall['样本数']}",
        f"Mia 一致数：{overall['一致数']}",
        f"Mia 一致率：{overall['一致率']}%",
        f"旧模型一致率：{old_accuracy:.2f}%",
        "",
        "按来源：",
    ]
    for row in summaries:
        if row["分组维度"] == "来源":
            report.append(f"- {row['分组']}：{row['一致率']}%")
    report += ["按人工标签："]
    for row in summaries:
        if row["分组维度"] == "人工情感":
            report.append(f"- {row['分组']}：{row['一致率']}%")
    report += ["按 Mia 置信度："]
    for row in summaries:
        if row["分组维度"] == "Mia置信度":
            report.append(f"- {row['分组']}置信度：{row['一致率']}%")
    report += [
        "",
        "注意：这 60 条样本最初按旧模型预测结果分层，",
        "不是独立的 Mia 验证集；正式采用 Mia 前，建议重新抽一批新样本。",
    ]
    OUT_REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")

    print(f"已写入：{OUT_DETAIL}")
    print(f"已写入：{OUT_SUMMARY}")
    print(f"已写入：{OUT_CONFUSION}")
    print(f"已写入：{OUT_REPORT}")
    print(f"Mia 一致率：{overall['一致率']}%")


if __name__ == "__main__":
    main()
