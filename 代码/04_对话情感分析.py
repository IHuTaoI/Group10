# -*- coding: utf-8 -*-
r"""
第 4 步：给小说对白和动画字幕做情感分析。

输入：
    数据结果\小说_对话文本_v1.csv
    数据结果\动画_对话文本_v1.csv
输出：
    数据结果\小说_对白情感_v1.csv
    数据结果\动画_字幕情感_v1.csv
    数据结果\对话_情感分布_v1.csv
    数据结果\情感分析_模型说明_v1.txt

分析单位：
    1. 小说：一条引号对白作为一个分析单位；
    2. 动画：一个字幕条作为一个分析单位，但模型输入使用
       前后各 2 条字幕作为上下文；情感标签记在中间这条字幕上。
       这样只依赖字幕顺序，不使用时间，也不依赖小说。

模型：
    lxyuan/distilbert-base-multilingual-cased-sentiments-student
    三分类：positive / neutral / negative

注意：
    这是模型预测，不是人工标注；低置信度和改写语境仍需抽查。
"""

import csv
import math
from collections import Counter, defaultdict
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "数据结果"

NOVEL_CSV = DATA_DIR / "小说_对话文本_v1.csv"
ANIME_CSV = DATA_DIR / "动画_对话文本_v1.csv"

OUT_NOVEL = DATA_DIR / "小说_对白情感_v1.csv"
OUT_ANIME = DATA_DIR / "动画_字幕情感_v1.csv"
OUT_DISTRIBUTION = DATA_DIR / "对话_情感分布_v1.csv"
OUT_MODEL_REPORT = DATA_DIR / "情感分析_模型说明_v1.txt"

MODEL_NAME = "lxyuan/distilbert-base-multilingual-cased-sentiments-student"
MODEL_REVISION = "cf991100d706c13c0a080c097134c05b7f436c45"
MAX_LENGTH = 512
BATCH_SIZE = 64
LOW_CONFIDENCE = 0.60

LABEL_MAP = {
    "positive": "正面",
    "neutral": "中性",
    "negative": "负面",
}


def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def build_animation_context(rows):
    """
    为每条字幕构建上下文。
    只取同一集前后各 2 条字幕，不使用时间，不使用小说。
    """
    by_episode = defaultdict(list)
    for index, row in enumerate(rows):
        by_episode[row["集数"]].append(index)
    contexts = {}
    for episode, indices in by_episode.items():
        for position, row_index in enumerate(indices):
            start = max(0, position - 2)
            end = min(len(indices), position + 3)
            window = [rows[indices[k]]["字幕文本"] for k in range(start, end)]
            contexts[row_index] = "".join(window)
    return contexts


def load_model():
    """加载预训练三分类情感模型，优先使用 GPU，若没有则用 CPU。"""
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tokenizer = AutoTokenizer.from_pretrained(
        MODEL_NAME, revision=MODEL_REVISION
    )
    model = AutoModelForSequenceClassification.from_pretrained(
        MODEL_NAME, revision=MODEL_REVISION
    )
    model.to(device)
    model.eval()
    return tokenizer, model, device


def predict_sentiments(texts, tokenizer, model, device):
    """
    批量预测情感。
    返回每条文本的：标签、置信度、三类概率、极性分。
    极性分 = 正面概率 - 负面概率。
    """
    results = []
    for start in range(0, len(texts), BATCH_SIZE):
        batch = texts[start:start + BATCH_SIZE]
        encoded = tokenizer(
            batch,
            padding=True,
            truncation=True,
            max_length=MAX_LENGTH,
            return_tensors="pt",
        ).to(device)
        with torch.no_grad():
            logits = model(**encoded).logits
            probs = torch.softmax(logits, dim=-1).cpu().tolist()
        for probability in probs:
            probabilities = {}
            for index, value in enumerate(probability):
                raw_label = model.config.id2label.get(index, str(index))
                label = LABEL_MAP.get(str(raw_label).lower(), str(raw_label))
                probabilities[label] = float(value)
            ordered = sorted(probabilities.items(), key=lambda item: -item[1])
            label, confidence = ordered[0]
            positive = probabilities.get("正面", 0.0)
            neutral = probabilities.get("中性", 0.0)
            negative = probabilities.get("负面", 0.0)
            results.append({
                "情感标签": label,
                "置信度": round(confidence, 4),
                "正面概率": round(positive, 4),
                "中性概率": round(neutral, 4),
                "负面概率": round(negative, 4),
                "极性分": round(positive - negative, 4),
                "是否低置信度": "是" if confidence < LOW_CONFIDENCE else "否",
            })
        print(f"已预测 {min(start + BATCH_SIZE, len(texts))}/{len(texts)}")
    return results


def summary_rows(source, results):
    """按情感标签汇总一个语料的情感分布。"""
    total = len(results)
    counts = Counter(row["情感标签"] for row in results)
    rows = []
    for label in ("正面", "中性", "负面"):
        count = counts.get(label, 0)
        subset = [row for row in results if row["情感标签"] == label]
        rows.append({
            "来源": source,
            "情感标签": label,
            "数量": count,
            "占比": round(count / total * 100, 2) if total else 0,
            "平均极性分": (
                round(sum(float(row["极性分"]) for row in subset) / len(subset), 4)
                if subset else 0
            ),
            "平均置信度": (
                round(sum(float(row["置信度"]) for row in subset) / len(subset), 4)
                if subset else 0
            ),
        })
    return rows


def main():
    for path in (NOVEL_CSV, ANIME_CSV):
        if not path.exists():
            raise FileNotFoundError(f"找不到输入文件：{path}")
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    novel_rows = read_csv(NOVEL_CSV)
    anime_rows = read_csv(ANIME_CSV)

    print("加载情感模型：", MODEL_NAME)
    tokenizer, model, device = load_model()
    print("推理设备：", device)

    # 小说：每条对白单独判断。
    novel_texts = [row["对白文本"] for row in novel_rows]
    novel_results = predict_sentiments(novel_texts, tokenizer, model, device)

    # 动画：每条字幕使用前后各 2 条字幕作为上下文。
    animation_contexts = build_animation_context(anime_rows)
    anime_texts = [animation_contexts[index] for index in range(len(anime_rows))]
    anime_results = predict_sentiments(anime_texts, tokenizer, model, device)

    novel_output = []
    for row, result, text in zip(novel_rows, novel_results, novel_texts):
        novel_output.append({
            "对白编号": row["对白编号"],
            "章节号": row["章节号"],
            "章节标题": row["章节标题"],
            "段落号": row["段落号"],
            "对白文本": row["对白文本"],
            "情感分析文本": text,
            "情感标签": result["情感标签"],
            "置信度": result["置信度"],
            "正面概率": result["正面概率"],
            "中性概率": result["中性概率"],
            "负面概率": result["负面概率"],
            "极性分": result["极性分"],
            "是否低置信度": result["是否低置信度"],
        })

    anime_output = []
    for index, (row, result) in enumerate(zip(anime_rows, anime_results)):
        anime_output.append({
            "字幕编号": row["字幕编号"],
            "集数": row["集数"],
            "集标题": row["集标题"],
            "字幕序号": row["字幕序号"],
            "字幕文本": row["字幕文本"],
            "情感分析文本": animation_contexts[index],
            "情感标签": result["情感标签"],
            "置信度": result["置信度"],
            "正面概率": result["正面概率"],
            "中性概率": result["中性概率"],
            "负面概率": result["负面概率"],
            "极性分": result["极性分"],
            "是否低置信度": result["是否低置信度"],
        })

    novel_fields = [
        "对白编号", "章节号", "章节标题", "段落号", "对白文本",
        "情感分析文本", "情感标签", "置信度",
        "正面概率", "中性概率", "负面概率", "极性分", "是否低置信度",
    ]
    anime_fields = [
        "字幕编号", "集数", "集标题", "字幕序号", "字幕文本",
        "情感分析文本", "情感标签", "置信度",
        "正面概率", "中性概率", "负面概率", "极性分", "是否低置信度",
    ]
    write_csv(OUT_NOVEL, novel_fields, novel_output)
    write_csv(OUT_ANIME, anime_fields, anime_output)

    distribution = summary_rows("小说", novel_results) + summary_rows("动画", anime_results)
    distribution_fields = [
        "来源", "情感标签", "数量", "占比", "平均极性分", "平均置信度",
    ]
    write_csv(OUT_DISTRIBUTION, distribution_fields, distribution)

    report = [
        "对话情感分析模型说明（v1）",
        "",
        f"模型：{MODEL_NAME}",
        f"模型版本：{MODEL_REVISION}",
        "标签：positive→正面，neutral→中性，negative→负面",
        f"输入最大长度：{MAX_LENGTH} token",
        f"批大小：{BATCH_SIZE}",
        f"低置信度阈值：{LOW_CONFIDENCE}",
        "",
        "小说：一条引号对白一个情感单位。",
        "动画：一条字幕一个情感单位，模型输入使用同集前后各 2 条字幕，"
        "情感标签记在当前字幕上。",
        "",
        "低置信度比例：",
        f"- 小说：{sum(row['是否低置信度'] == '是' for row in novel_results)}"
        f"/{len(novel_results)}",
        f"- 动画：{sum(row['是否低置信度'] == '是' for row in anime_results)}"
        f"/{len(anime_results)}",
        "",
        "注意：",
        "1. 模型预测不是人工标注；",
        "2. 动画字幕存在片段化，当前用上下文窗口缓解，但不等于完整句子；",
        "3. 情感标签描述的是对话文本的情绪倾向，不判断说话人，也不代表人物真实情绪。",
    ]
    OUT_MODEL_REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")

    print(f"已写入：{OUT_NOVEL}")
    print(f"已写入：{OUT_ANIME}")
    print(f"已写入：{OUT_DISTRIBUTION}")
    print(f"已写入：{OUT_MODEL_REPORT}")


if __name__ == "__main__":
    main()
