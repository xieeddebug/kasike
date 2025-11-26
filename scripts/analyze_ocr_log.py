#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
分析OCR处理日志，统计文档处理情况
"""

import re
from collections import defaultdict

def analyze_ocr_log(log_file: str):
    """分析OCR日志文件"""
    
    with open(log_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 解析文档处理记录
    documents = []
    
    # 正则模式
    # 开始处理: 📷 使用Tesseract OCR处理: xxx.pdf (超时: 600秒)
    start_pattern = r'📷 使用Tesseract OCR处理: (.+?) \(超时: \d+秒\)'
    # 页数: 📄 PDF共 X 页
    pages_pattern = r'📄 PDF共 (\d+) 页'
    # OCR完成: ✅ OCR完成: 成功识别 X/Y 页，耗时 X秒
    ocr_success_pattern = r'✅ OCR完成: 成功识别 (\d+)/(\d+) 页，耗时 ([\d.]+)秒'
    # OCR超时: ⏰ OCR处理超时
    ocr_timeout_pattern = r'⏰ OCR处理超时.*降级为文本提取'
    # 文本提取成功: ✅ 文本提取完成，提取了 X 个字符
    text_extract_pattern = r'✅ 文本提取完成，提取了 (\d+) 个字符'
    # 文本提取失败: ⚠️ 文本提取结果为空
    text_empty_pattern = r'⚠️\s*文本提取结果为空'
    
    lines = content.split('\n')
    
    current_doc = None
    
    for i, line in enumerate(lines):
        # 检查是否是新文档开始
        start_match = re.search(start_pattern, line)
        if start_match:
            # 保存上一个文档（如果有）
            if current_doc and 'method' not in current_doc:
                current_doc['method'] = '未知'
                current_doc['time'] = '未知'
                documents.append(current_doc)
            
            current_doc = {
                'name': start_match.group(1),
                'pages': 0,
                'method': None,
                'time': None,
                'success_pages': 0,
                'chars': 0
            }
            continue
        
        if current_doc is None:
            continue
            
        # 检查页数
        pages_match = re.search(pages_pattern, line)
        if pages_match:
            current_doc['pages'] = int(pages_match.group(1))
            continue
        
        # 检查OCR成功
        ocr_match = re.search(ocr_success_pattern, line)
        if ocr_match:
            current_doc['success_pages'] = int(ocr_match.group(1))
            current_doc['method'] = 'OCR'
            current_doc['time'] = float(ocr_match.group(3))
            documents.append(current_doc)
            current_doc = None
            continue
        
        # 检查OCR超时
        if re.search(ocr_timeout_pattern, line):
            current_doc['method'] = '文本提取(OCR超时)'
            continue
        
        # 检查文本提取成功
        text_match = re.search(text_extract_pattern, line)
        if text_match:
            if current_doc['method'] is None:
                current_doc['method'] = '文本提取'
            current_doc['chars'] = int(text_match.group(1))
            current_doc['time'] = 600.0  # 超时后降级
            documents.append(current_doc)
            current_doc = None
            continue
        
        # 检查文本提取失败
        if re.search(text_empty_pattern, line):
            if current_doc:
                if current_doc['method'] is None:
                    current_doc['method'] = '文本提取(失败)'
                else:
                    current_doc['method'] += '(失败)'
                current_doc['time'] = 600.0
                documents.append(current_doc)
                current_doc = None
            continue
    
    # 处理最后一个文档
    if current_doc and current_doc.get('method'):
        documents.append(current_doc)
    
    return documents


def print_report(documents):
    """打印统计报告"""
    
    print("=" * 120)
    print("📊 文档处理统计报告")
    print("=" * 120)
    
    # 统计
    total_docs = len(documents)
    ocr_docs = [d for d in documents if d['method'] == 'OCR']
    text_docs = [d for d in documents if '文本提取' in str(d['method'])]
    failed_docs = [d for d in documents if '失败' in str(d['method'])]
    
    total_pages = sum(d['pages'] for d in documents)
    total_time = sum(d['time'] for d in documents if isinstance(d['time'], (int, float)))
    
    print(f"\n📈 总体统计:")
    print(f"   - 处理文档总数: {total_docs}")
    print(f"   - OCR处理: {len(ocr_docs)} 个")
    print(f"   - 文本提取(OCR超时降级): {len([d for d in text_docs if 'OCR超时' in str(d['method'])])} 个")
    print(f"   - 处理失败: {len(failed_docs)} 个")
    print(f"   - 总页数: {total_pages} 页")
    print(f"   - 总处理时间: {total_time/60:.1f} 分钟 ({total_time/3600:.1f} 小时)")
    
    # 详细列表
    print("\n" + "=" * 120)
    print(f"{'序号':<4} {'处理方式':<20} {'页数':<6} {'耗时(秒)':<10} {'文档名称'}")
    print("-" * 120)
    
    for i, doc in enumerate(documents, 1):
        time_str = f"{doc['time']:.1f}" if isinstance(doc['time'], (int, float)) else str(doc['time'])
        method = doc['method'] or '未知'
        # 截断文件名
        name = doc['name']
        if len(name) > 70:
            name = name[:67] + "..."
        print(f"{i:<4} {method:<20} {doc['pages']:<6} {time_str:<10} {name}")
    
    print("=" * 120)
    
    # OCR超时的文档（需要特别关注）
    timeout_docs = [d for d in documents if 'OCR超时' in str(d['method'])]
    if timeout_docs:
        print(f"\n⚠️  OCR超时降级为文本提取的文档 ({len(timeout_docs)} 个):")
        for doc in timeout_docs:
            print(f"   - {doc['name']} ({doc['pages']}页, {doc['chars']:,}字符)")
    
    # 失败的文档
    if failed_docs:
        print(f"\n❌ 处理失败的文档 ({len(failed_docs)} 个):")
        for doc in failed_docs:
            print(f"   - {doc['name']} ({doc['pages']}页)")
    
    # 按处理时间排序（最耗时的前10个）
    sorted_by_time = sorted([d for d in documents if isinstance(d['time'], (int, float))], 
                           key=lambda x: x['time'], reverse=True)
    print(f"\n⏱️  处理时间最长的10个文档:")
    for doc in sorted_by_time[:10]:
        print(f"   - {doc['time']:.1f}秒 ({doc['pages']}页): {doc['name'][:60]}...")
    
    # 按页数排序（页数最多的前10个）
    sorted_by_pages = sorted(documents, key=lambda x: x['pages'], reverse=True)
    print(f"\n📄 页数最多的10个文档:")
    for doc in sorted_by_pages[:10]:
        method = doc['method'] or '未知'
        print(f"   - {doc['pages']}页 [{method}]: {doc['name'][:60]}...")
    
    # 导出CSV
    print("\n" + "=" * 120)
    csv_file = log_file.replace('.log', '_stats.csv')
    with open(csv_file, 'w', encoding='utf-8-sig') as f:
        f.write("序号,处理方式,页数,耗时(秒),提取字符数,文档名称\n")
        for i, doc in enumerate(documents, 1):
            time_str = f"{doc['time']:.1f}" if isinstance(doc['time'], (int, float)) else str(doc['time'])
            f.write(f"{i},{doc['method']},{doc['pages']},{time_str},{doc['chars']},\"{doc['name']}\"\n")
    print(f"📁 统计结果已导出到: {csv_file}")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        log_file = sys.argv[1]
    else:
        log_file = "/Users/a11/Desktop/比赛/喀斯特/log/ocr_full_run_20251126_112629.log"
    
    print(f"📖 正在分析日志: {log_file}")
    documents = analyze_ocr_log(log_file)
    print_report(documents)

