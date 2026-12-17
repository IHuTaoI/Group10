# -*- coding: utf-8 -*-
r"""
第 7 步：从情感分析结果中分层抽取人工核对样本。

输入：
    数据结果\小说_对白情感_v1.csv
    数据结果\动画_字幕情感_v1.csv
输出：
    人工核对\情感人工核对_样本_v1.csv   （只给文本，看不到模型标签）
    人工核对\情感人工核对_答案_v1.csv   （模型标签和置信度，供核对使用）
    人工核对\情感人工核对_说明_v1.txt

抽样设计：
    按“来源 × 预测情感 × 高低置信度”分层；
    每个分层抽 5 条，共 60 条：
    小说/动画 × 正面/中性/负面 × 低置信度/高置信度。

为什么拆成样本和答案：
    先盲评再对照模型，避免看到模型预测后产生确认偏差。
"""

import csv
import random
from collections import Counter
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "数据结果"
CHECK_DIR = PROJECT_DIR / "人工核对"

NOVEL_SENTIMENT = DATA_DIR / "小说_对白情感_v1.csv"
ANIME_SENTIMENT = DATA_DIR / "动画_字幕情感_v1.csv"

OUT_SAMPLE = CHECK_DIR / "情感人工核对_样本_v1.csv"
OUT_ANSWER = CHECK_DIR / "情感人工核对_答案_v1.csv"
OUT_REPORT = CHECK_DIR / "情感人工核对_说明_v1.txt"

SAMPLE_PER_STRATUM = 5
RANDOM_SEED = 20261217
LABELS = ["正面", "中性", "负面"]


def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    for path in (NOVEL_SENTIMENT, ANIME_SENTIMENT):
        if not path.exists():
            raise FileNotFoundError(f"找不到输入文件：{path}")
    CHECK_DIR.mkdir(parents=True, exist_ok=True)

    # 已有样本时不覆盖，避免把已经填好的人工结论覆盖掉。
    if OUT_SAMPLE.exists():
        print(f"样本已存在，跳过重新抽样：{OUT_SAMPLE}")
        print("如需重新抽样，请先备份或删除样本文件和答案文件，再运行本脚本。")
        return

    novel_rows = read_csv(NOVEL_SENTIMENT)
    anime_rows = read_csv(ANIME_SENTIMENT)

    strata = {}
    for source, rows in (("小说", novel_rows), ("动画", anime_rows)):
        for row in rows:
            label = row["情感标签"]
            confidence_group = "低" if row["是否低置信度"] == "是" else "高"
            strata.setdefault((source, label, confidence_group), []).append(row)

    rng = random.Random(RANDOM_SEED)
    sample = []
    sample_counts = {}
    for source in ("小说", "动画"):
        for label in LABELS:
            for confidence_group in ("低", "高"):
                key = (source, label, confidence_group)
                pool = sorted(
                    strata.get(key, []),
                    key=lambda row: row["对白编号"] if source == "小说" else row["字幕编号"],
                )
                chosen = rng.sample(pool, min(SAMPLE_PER_STRATUM, len(pool)))
                sample_counts[key] = len(chosen)
                for row in chosen:
                    sample.append((source, label, confidence_group, row))

    sample.sort(key=lambda item: (
        ("小说", "动画").index(item[0]),
        LABELS.index(item[1]),
        ("低", "高").index(item[2]),
        item[3]["对白编号"] if item[0] == "小说" else item[3]["字幕编号"],
    ))

    sample_rows = []
    answer_rows = []
    for index, (source, label, confidence_group, row) in enumerate(sample, start=1):
        sample_id = f"E{index:04d}"
        if source == "小说":
            unit_id = row["对白编号"]
            location = row["章节号"]
            current_text = row["对白文本"]
            context = row["情感分析文本"]
        else:
            unit_id = row["字幕编号"]
            location = row["集数"]
            current_text = row["字幕文本"]
            context = row["情感分析文本"]
        sample_rows.append({
            "抽样编号": sample_id,
            "来源": source,
            "单位编号": unit_id,
            "章节或集数": location,
            "当前文本": current_text,
            "上下文": context,
            "人工情感": "",
            "复核备注": "",
        })
        answer_rows.append({
            "抽样编号": sample_id,
            "来源": source,
            "单位编号": unit_id,
            "模型预测标签": label,
            "模型置信度": row["置信度"],
            "是否低置信度": "是" if confidence_group == "低" else "否",
            "正面概率": row["正面概率"],
            "中性概率": row["中性概率"],
            "负面概率": row["负面概率"],
        })

    write_csv(
        OUT_SAMPLE,
        ["抽样编号", "来源", "单位编号", "章节或集数", "当前文本", "上下文", "人工情感", "复核备注"],
        sample_rows,
    )
    write_csv(
        OUT_ANSWER,
        ["抽样编号", "来源", "单位编号", "模型预测标签", "模型置信度", "是否低置信度", "正面概率", "中性概率", "负面概率"],
        answer_rows,
    )

    report = [
        "情感人工核对说明（v1）",
        "",
        "样本设计：来源 × 模型预测情感 × 高低置信度，每个分层 5 条，共 60 条。",
        f"随机种子：{RANDOM_SEED}（重复运行得到同一批样本）。",
        "",
        "怎么填写：",
        "1. 只打开‘情感人工核对_样本_v1.csv’，先不要看答案文件；",
        "2. 在‘人工情感’列填写：1=正面、0=中性、-1=负面，或直接写中文；",
        "   无法判断可填 ? / X / 仍无法判断；",
        "3. 小说按整条引号对白判断；",
        "4. 动画按“当前文本”判断，但可以参考“上下文”里的前后字幕；",
        "5. 把判断依据或疑难写在“复核备注”；",
        "6. 填完后再打开答案文件或运行汇总脚本对照。",
        "",
        "情感判断参考：",
        "正面：称赞、感谢、喜悦、善意、希望、庆幸；",
        "负面：威胁、辱骂、敌意、冲突、危险、愤怒、厌恶、绝望；",
        "中性：陈述、问候、请求、普通提问，没有明显正负倾向；",
        "仍无法判断：上下文不足或明显混合。",
        "",
        "各层抽样数：",
    ]
    for source in ("小说", "动画"):
        for label in LABELS:
            for confidence_group in ("低", "高"):
                key = (source, label, confidence_group)
                report.append(f"- {source}/{label}/{confidence_group}置信度：{sample_counts.get(key, 0)} 条")
    report += [
        "",
        "注意：因为每个分层抽样数量相同，本样本的分层比例不是原始语料比例；",
        "准确率应分来源、分情感类别、分高低置信度看，不能只把 60 条简单混在一起。",
    ]
    OUT_REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")

    print(f"已写入：{OUT_SAMPLE}")
    print(f"已写入：{OUT_ANSWER}")
    print(f"已写入：{OUT_REPORT}")
    print(f"样本总数：{len(sample_rows)}")


if __name__ == "__main__":
    main()
