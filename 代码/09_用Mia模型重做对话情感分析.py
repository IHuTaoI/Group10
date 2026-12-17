# -*- coding: utf-8 -*-
r"""
第 9 步：改用中文情感模型 Mia-decider-2B 重新分析全部对话。

为什么换成 Mia：
    旧模型 lxyuan 在 60 条人工核对样本上一致率只有 48.33%；
    Mia 在同一批样本上使用“上下文”后一致率为 73.33%，适合作为改进版。

输入：
    数据结果\小说_对话文本_v1.csv
    数据结果\动画_对话文本_v1.csv
    模型\mia-decider-2b\
输出：
    数据结果\小说_对白情感_Mia_v1.csv
    数据结果\动画_字幕情感_Mia_v1.csv
    数据结果\对话_情感分布_Mia_v1.csv
    数据结果\情感分析_模型说明_Mia_v1.txt

模型：
    leafiy/mia-decider-2b
    三分类：负面 / 中性 / 正面

实现说明：
    - 使用 GPU 环境 fanren-gpu；
    - 为兼容当前 decider-ai/transformers 版本，关闭 CUDA graph，
      使用 system_one 的内部批量路径；
    - 批量大小 16，对应模型卡建议的显存档位；
    - 小说：一条引号对白；
    - 动画：当前字幕 + 同集前后各 2 条字幕上下文。
"""

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import torch
from decider import temperature as TT
from decider.infer import Decider
from decider.systemone import assemble

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "数据结果"
MODEL_DIR = PROJECT_DIR / "模型" / "mia-decider-2b"

NOVEL_CSV = DATA_DIR / "小说_对话文本_v1.csv"
ANIME_CSV = DATA_DIR / "动画_对话文本_v1.csv"

OUT_NOVEL = DATA_DIR / "小说_对白情感_Mia_v1.csv"
OUT_ANIME = DATA_DIR / "动画_字幕情感_Mia_v1.csv"
OUT_DISTRIBUTION = DATA_DIR / "对话_情感分布_Mia_v1.csv"
OUT_REPORT = DATA_DIR / "情感分析_模型说明_Mia_v1.txt"

MODEL_REVISION = "0b72bd052a383e62e6558221e2d1ae7925a62b10"
BATCH_SIZE = 16
LOW_CONFIDENCE = 0.60

LABELS = ("正面", "中性", "负面")


def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def build_animation_context(rows):
    """同一集前后各 2 条字幕作为上下文；只按顺序，不使用时间。"""
    by_episode = defaultdict(list)
    for index, row in enumerate(rows):
        by_episode[row["集数"]].append(index)
    contexts = {}
    for indices in by_episode.values():
        for position, row_index in enumerate(indices):
            start = max(0, position - 2)
            end = min(len(indices), position + 3)
            contexts[row_index] = "".join(
                rows[indices[k]]["字幕文本"] for k in range(start, end)
            )
    return contexts


def batch_system_one(decider, texts, questions, batch_size=BATCH_SIZE):
    """
    system_one 的 GPU 批量版本。
    decider-ai 当前版本的 schema() 在本机 transformers 5.27 下会报缓存 API 错误，
    因此直接用它的内部批量接口，保持与 system_one 相同的 prompt 和题目定义。
    """
    outputs = []
    for start in range(0, len(texts), batch_size):
        chunk = texts[start:start + batch_size]
        all_items = []
        entries = []
        for text in chunk:
            questions_rendered, index, items = decider._system_one_items(
                text,
                questions,
                independent=True,
                max_state_tokens=32768,
                layout="state_first",
                isolated=None,
            )
            all_items.extend(items)
            entries.append((questions_rendered, index, len(items)))

        flat_probs = decider._system_one_probs(
            all_items,
            "state_first",
            max_fwd_tokens=65536,
            temperature=TT.for_items(
                decider.T, decider.T_by_type, all_items
            ),
        )
        cursor = 0
        for questions_rendered, index, size in entries:
            outputs.append(
                assemble(
                    questions_rendered,
                    index,
                    flat_probs[cursor:cursor + size],
                )
            )
            cursor += size

        print(
            f"已预测 {min(start + batch_size, len(texts))}/{len(texts)}"
        )
    return outputs


def convert_result(answer):
    """把 Mia 的答案转换成统一的表结构。"""
    sentiment = answer["sentiment"]
    choice = sentiment["choice"]
    probabilities = sentiment.get("probabilities", {})
    positive = float(probabilities.get("正面", 0.0))
    neutral = float(probabilities.get("中性", 0.0))
    negative = float(probabilities.get("负面", 0.0))
    confidence = float(sentiment.get("confidence", 0.0))
    return {
        "情感标签": choice,
        "置信度": round(confidence, 4),
        "正面概率": round(positive, 4),
        "中性概率": round(neutral, 4),
        "负面概率": round(negative, 4),
        "极性分": round(positive - negative, 4),
        "是否低置信度": "是" if confidence < LOW_CONFIDENCE else "否",
    }


def summary_rows(source, results):
    total = len(results)
    counts = Counter(row["情感标签"] for row in results)
    rows = []
    for label in LABELS:
        subset = [row for row in results if row["情感标签"] == label]
        rows.append({
            "来源": source,
            "情感标签": label,
            "数量": len(subset),
            "占比": round(len(subset) / total * 100, 2) if total else 0,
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
    if not (MODEL_DIR / "final").exists():
        raise FileNotFoundError(f"找不到 Mia 模型：{MODEL_DIR}")
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    novel_rows = read_csv(NOVEL_CSV)
    anime_rows = read_csv(ANIME_CSV)

    print("加载 Mia 模型：", MODEL_DIR)
    decider = Decider(str(MODEL_DIR / "final"), use_graphs=False)
    print("推理设备：", decider.dev)
    questions = json.loads(
        (MODEL_DIR / "questions.json").read_text(encoding="utf-8")
    )

    novel_texts = [row["对白文本"] for row in novel_rows]
    animation_contexts = build_animation_context(anime_rows)
    anime_texts = [animation_contexts[index] for index in range(len(anime_rows))]

    novel_answers = batch_system_one(decider, novel_texts, questions)
    anime_answers = batch_system_one(decider, anime_texts, questions)

    novel_results = [convert_result(item) for item in novel_answers]
    anime_results = [convert_result(item) for item in anime_answers]

    novel_output = []
    for row, text, result in zip(novel_rows, novel_texts, novel_results):
        novel_output.append({
            "对白编号": row["对白编号"],
            "章节号": row["章节号"],
            "章节标题": row["章节标题"],
            "段落号": row["段落号"],
            "对白文本": row["对白文本"],
            "情感分析文本": text,
            **result,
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
            **result,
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

    distribution = (
        summary_rows("小说", novel_results)
        + summary_rows("动画", anime_results)
    )
    write_csv(
        OUT_DISTRIBUTION,
        ["来源", "情感标签", "数量", "占比", "平均极性分", "平均置信度"],
        distribution,
    )

    report = [
        "Mia 对话情感分析模型说明（v1）",
        "",
        "模型：leafiy/mia-decider-2b",
        f"模型版本：{MODEL_REVISION}",
        "标签：负面 / 中性 / 正面",
        f"推理设备：{decider.dev}",
        f"批大小：{BATCH_SIZE}",
        f"低置信度阈值：{LOW_CONFIDENCE}",
        "",
        "小说：一条引号对白一个单位。",
        "动画：一条字幕一个单位，模型输入为同集前后各 2 条字幕。",
        "",
        "模型验证（旧 60 条人工样本，带上下文）：",
        "- Mia：44/60 = 73.33%",
        "- 旧模型 lxyuan：29/60 = 48.33%",
        "- 该 60 条样本最初按旧模型分层，仍需用新模型重新抽取验证样本。",
        "",
        "低置信度比例：",
        f"- 小说：{sum(row['是否低置信度'] == '是' for row in novel_results)}"
        f"/{len(novel_results)}",
        f"- 动画：{sum(row['是否低置信度'] == '是' for row in anime_results)}"
        f"/{len(anime_results)}",
        "",
        "注意：",
        "1. 模型输出仍是预测，不是人工标注；",
        "2. 动画用字幕上下文窗口缓解片段化，但不等于完整句子；",
        "3. 情感标签只描述对话语境，不判断说话人，也不代表人物真实情绪。",
    ]
    OUT_REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")

    print(f"已写入：{OUT_NOVEL}")
    print(f"已写入：{OUT_ANIME}")
    print(f"已写入：{OUT_DISTRIBUTION}")
    print(f"已写入：{OUT_REPORT}")


if __name__ == "__main__":
    main()
