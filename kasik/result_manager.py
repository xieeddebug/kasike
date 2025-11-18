#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   result_manager.py
@Time    :   2025/11/18
@Desc    :   结果管理模块，负责保存和处理答题结果
"""

import json
import os
from datetime import datetime


class ResultManager:
    """结果管理器"""

    def __init__(self, output_dir):
        self.output_dir = output_dir
        # 确保输出目录存在
        os.makedirs(output_dir, exist_ok=True)

    def save_results(self, results, stats):
        """保存答题结果"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = os.path.join(self.output_dir, f"answers_{timestamp}.json")

        # 构建输出数据
        output_payload = {
            "items": results,
            "statistics": stats,
            "timestamp": timestamp,
            "summary": self._generate_summary(results, stats)
        }

        # 保存到文件
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(output_payload, f, ensure_ascii=False, indent=2)

        print(f"\n✅ 所有答案已保存到 {output_file}")
        return output_file

    def _generate_summary(self, results, stats):
        """生成摘要信息"""
        summary = {
            "total_questions": len(results),
            "question_types": {
                "基础题": len([r for r in results if "基础" in r.get("question_type", "")]),
                "中级题": len([r for r in results if "中级" in r.get("question_type", "")]),
                "高级题": len([r for r in results if "高级" in r.get("question_type", "")])
            },
            "total_tokens": sum(r.get("token_count", 0) for r in results),
            "total_chars": sum(r.get("char_count", 0) for r in results),
            "success_count": len([r for r in results if not r.get("answer", "").startswith("生成答案时出错")]),
            "error_count": len([r for r in results if r.get("answer", "").startswith("生成答案时出错")])
        }
        return summary

    def save_intermediate_results(self, results, step_name):
        """保存中间结果用于调试"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        debug_file = os.path.join(self.output_dir, f"debug_{step_name}_{timestamp}.json")

        with open(debug_file, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)

        print(f"💾 中间结果已保存到 {debug_file}")
        return debug_file

    def load_previous_results(self, timestamp):
        """加载之前的结果"""
        result_file = os.path.join(self.output_dir, f"answers_{timestamp}.json")

        if os.path.exists(result_file):
            with open(result_file, "r", encoding="utf-8") as f:
                return json.load(f)
        else:
            return None

    def export_question_answer_pairs(self, results, format="csv"):
        """导出问答对为其他格式"""
        if format == "csv":
            output_file = os.path.join(
                self.output_dir,
                f"qa_pairs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            )
            with open(output_file, "w", encoding="utf-8-sig") as f:
                f.write("问题,答案\n")
                for result in results:
                    question = result.get("question", "").replace(",", "，")
                    answer = result.get("answer", "").replace("\n", " ").replace(",", "，")
                    answer = answer.replace('"', "'").replace("'", "´")
                    f.write(f'"{question}","{answer}"\n')
            print(f"📊 CSV格式问答对已导出到 {output_file}")
            return output_file

        elif format == "json":
            output_file = os.path.join(
                self.output_dir,
                f"qa_pairs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            )
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            print(f"📊 JSON格式问答对已导出到 {output_file}")
            return output_file
        else:
            print(f"⚠️  不支持的格式: {format}")
            return None

    def get_all_results_summary(self):
        """获取所有历史结果的摘要"""
        all_files = os.listdir(self.output_dir)
        result_files = [f for f in all_files if f.startswith("answers_") and f.endswith(".json")]

        summary = []
        for result_file in sorted(result_files):
            file_path = os.path.join(self.output_dir, result_file)
            timestamp_str = result_file.replace("answers_", "").replace(".json", "")

            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)

                summary.append({
                    "timestamp": timestamp_str,
  "file": result_file,
                    "total_questions": len(data.get("items", [])),
                    "statistics": data.get("statistics", {}),
                    "summary": data.get("summary", {})
                })
            except Exception as e:
                print(f"⚠️  读取文件 {result_file} 失败: {str(e)}")
                continue

        return summary

# 全局兼容函数
def save_results_multi_format(results, stats):
    """兼容旧需要的函数，保存多种格式的结果"""
    from config import config
    result_manager = ResultManager(config.OUTPUT_DIR)

    # 保存JSON格式
    result_manager.save_results(results, stats)

    # 保存CSV格式（如果数据量不大）
    if len(results) > 0 and len(results) <= 20:
        result_manager.export_question_answer_pairs(results, format="csv")

    print("\n📊 答题摘要已完成")


def print_questions_summary(stats):
    """打印问题摘要信息"""
    print("\n" + "=" * 80)
    print("📊 答题摘要")
    print("=" * 80)
    print(f"基础题：{stats.get('基础题', 0)} 道")
    print(f"中级题：{stats.get('中级题', 0)} 道")
    print(f"高级题：{stats.get('高级题', 0)} 道")
    total = sum(stats.values())
    print(f"总计：{total} 道")