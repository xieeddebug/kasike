#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   utils_ocr.py
@Time    :   2025/11/24
@Desc    :   全部使用OCR的PDF处理版本（重构版）
"""

import os
import json
import hashlib
import warnings
import atexit
import time
import re
import gc
from typing import Dict, List, Optional, Tuple, Union

import markdown
from tqdm import tqdm
import tiktoken
from bs4 import BeautifulSoup

# --- 依赖管理 ---
try:
    import pdfplumber  # type: ignore
except ImportError:  # pragma: no cover
    pdfplumber = None

try:
    from unstructured.partition.pdf import partition_pdf  # type: ignore
except ImportError:  # pragma: no cover
    partition_pdf = None

try:
    import pandas as pd  # type: ignore
except ImportError:  # pragma: no cover
    pd = None

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

try:
    from pdf2image import convert_from_path  # type: ignore
except ImportError:  # pragma: no cover
    convert_from_path = None

try:
    import pytesseract  # type: ignore
except ImportError:  # pragma: no cover
    pytesseract = None

# --- 全局配置 ---
enc = tiktoken.get_encoding("cl100k_base")

# --- 日志记录器 ---
_pdf_logger = None

def get_pdf_logger():
    """获取PDF处理日志记录器"""
    global _pdf_logger
    if _pdf_logger is None:
        try:
            # 尝试导入kasik的日志记录器
            import sys
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            kasik_dir = os.path.join(base_dir, "kasik")
            if kasik_dir not in sys.path:
                sys.path.insert(0, kasik_dir)
            from rag_logger import get_rag_logger
            _pdf_logger = get_rag_logger(log_dir=os.path.join(base_dir, "log"))
        except Exception as e:
            print(f"⚠️  无法加载日志记录器: {str(e)}")
            _pdf_logger = None
    return _pdf_logger

def log_pdf_processing(**kwargs):
    """记录PDF处理日志"""
    logger = get_pdf_logger()
    if logger:
        try:
            logger.log_pdf_processing(**kwargs)
        except Exception as e:
            print(f"⚠️  记录PDF日志失败: {str(e)}")

# --- 资源管理辅助函数 ---

def _suppress_multiprocessing_warnings():
    """抑制multiprocessing资源追踪警告"""
    import multiprocessing.resource_tracker as resource_tracker_module
    
    # Monkey patch: 屏蔽 resource_tracker 的警告
    # 注意：不同 Python 版本中，注册方法名可能不同 (register vs _register)
    
    # 尝试获取 register 方法（优先尝试公开的 register，其次是内部的 _register）
    original_register = getattr(resource_tracker_module, 'register', None)
    if original_register is None:
        original_register = getattr(resource_tracker_module, '_register', None)
    
    # 如果都没找到，就不做任何操作，避免报错
    if original_register is None:
        return

    def fix_register(name, rtype):
        if rtype == 'semaphore':
            return
        return original_register(name, rtype)

    # 覆盖原方法
    if hasattr(resource_tracker_module, 'register'):
        resource_tracker_module.register = fix_register
    if hasattr(resource_tracker_module, '_register'):
        resource_tracker_module._register = fix_register

    warnings.filterwarnings(
        "ignore",
        message=".*resource_tracker.*",
        category=UserWarning,
        module="multiprocessing.resource_tracker",
    )

    warnings.filterwarnings(
        "ignore",
        message=".*leaked.*semaphore.*",
        category=UserWarning,
    )

def _cleanup_on_exit():
    """程序退出时清理资源"""
    # 强制垃圾回收，清理所有未释放的资源
    gc.collect()
    
    # 注意：不要调用 multiprocessing.util._cleanup_tests()
    # 这是一个内部测试函数，调用它会清空资源注册表，导致正常的资源释放回调无法执行
    # 从而反而触发 resource_tracker 的"资源泄露"警告

# 注册警告抑制和清理函数
_suppress_multiprocessing_warnings()
atexit.register(_cleanup_on_exit)

# --- 核心功能类 ---

class TextSplitter:
    """负责文本分块的逻辑"""

    @staticmethod
    def get_chunk(text: str, max_token_len: int = 600, cover_content: int = 150) -> List[str]:
        chunk_text = []
        curr_len = 0
        curr_chunk = ""
        token_len = max_token_len - cover_content
        lines = text.splitlines()

        for line in lines:
            line = line.strip()
            line_len = len(enc.encode(line))

            if line_len > max_token_len:
                # 处理超长行
                if curr_chunk:
                    chunk_text.append(curr_chunk)
                    curr_chunk = ""
                    curr_len = 0

                line_tokens = enc.encode(line)
                num_chunks = (len(line_tokens) + token_len - 1) // token_len

                for i in range(num_chunks):
                    start_token = i * token_len
                    end_token = min(start_token + token_len, len(line_tokens))
                    chunk_tokens = line_tokens[start_token:end_token]
                    chunk_part = enc.decode(chunk_tokens)

                    if i > 0 and chunk_text:
                        prev_chunk = chunk_text[-1]
                        cover_part = (
                            prev_chunk[-cover_content:]
                            if len(prev_chunk) > cover_content
                            else prev_chunk
                        )
                        chunk_part = cover_part + chunk_part

                    chunk_text.append(chunk_part)

                curr_chunk = ""
                curr_len = 0

            elif curr_len + line_len + 1 <= token_len:
                if curr_chunk:
                    curr_chunk += "\n"
                    curr_len += 1
                curr_chunk += line
                curr_len += line_len
            else:
                if curr_chunk:
                    chunk_text.append(curr_chunk)

                if chunk_text:
                    prev_chunk = chunk_text[-1]
                    cover_part = (
                        prev_chunk[-cover_content:]
                        if len(prev_chunk) > cover_content
                        else prev_chunk
                    )
                    curr_chunk = cover_part + "\n" + line
                    curr_len = len(enc.encode(cover_part)) + 1 + line_len
                else:
                    curr_chunk = line
                    curr_len = line_len

        if curr_chunk:
            chunk_text.append(curr_chunk)

        return chunk_text

class PDFProcessor:
    """处理PDF文件的各种策略"""

    @staticmethod
    def extract_text_with_fitz(file_path: str, log_result: bool = False) -> str:
        """使用PyMuPDF提取PDF文本（降级方案）"""
        if fitz is None:
            return ""
        start_time = time.time()
        try:
            doc = fitz.open(file_path)
            text = ""
            page_count = len(doc)
            for page in doc:
                text += page.get_text()
            doc.close()
            
            if log_result:
                log_pdf_processing(
                    file_path=file_path, method="PyMuPDF",
                    page_count=page_count, success_pages=page_count, char_count=len(text),
                    processing_time=time.time()-start_time, status="success"
                )
            return text
        except Exception as e:
            print(f"⚠️  PyMuPDF文本提取失败: {str(e)}")
            if log_result:
                log_pdf_processing(
                    file_path=file_path, method="PyMuPDF",
                    page_count=0, success_pages=0, char_count=0,
                    processing_time=time.time()-start_time, status="failed", error_msg=str(e)[:200]
                )
            return ""

    @classmethod
    def read_pdf_ocr(cls, file_path: str, lang: str = "chi_sim+eng", dpi: int = 200, timeout: int = 600) -> str:
        """全OCR版本的PDF读取 - 逐页处理避免资源泄漏"""
        if pytesseract is None or convert_from_path is None:
            raise ImportError("需要安装 pytesseract 和 pdf2image")

        print(f"📷 使用Tesseract OCR处理: {os.path.basename(file_path)} (超时: {timeout}秒)")
        start_time = time.time()
        total_pages = 0
        success_count = 0
        
        try:
            # 先获取PDF总页数
            total_pages = cls._get_pdf_page_count(file_path)
            if total_pages == 0:
                print(f"⚠️  无法获取PDF页数，降级为文本提取...")
                result = cls._fallback_to_fitz(file_path)
                log_pdf_processing(
                    file_path=file_path, method="PyMuPDF(fallback)", 
                    page_count=0, success_pages=0, char_count=len(result),
                    processing_time=time.time()-start_time, status="fallback"
                )
                return result
            
            print(f"   📄 PDF共 {total_pages} 页，采用逐页OCR处理...")
            
            all_text = []
            
            # 逐页处理，避免一次性加载所有页面
            for page_num in range(1, total_pages + 1):
                elapsed = time.time() - start_time
                if elapsed > timeout:
                    print(f"⏰ OCR处理超时（{elapsed:.1f}秒 > {timeout}秒），降级为文本提取...")
                    gc.collect()
                    result = cls._fallback_to_fitz(file_path)
                    log_pdf_processing(
                        file_path=file_path, method="OCR->PyMuPDF(timeout)",
                        page_count=total_pages, success_pages=success_count, char_count=len(result),
                        processing_time=time.time()-start_time, status="timeout"
                    )
                    return result
                
                try:
                    # 逐页转换，每次只处理一页
                    with warnings.catch_warnings():
                        warnings.filterwarnings("ignore", category=UserWarning)
                        images = convert_from_path(
                            file_path,
                            dpi=dpi,
                            first_page=page_num,
                            last_page=page_num,
                            thread_count=1,
                            strict=False,
                            use_pdftocairo=True,  # 使用pdftocairo更稳定
                        )
                    
                    if images:
                        image = images[0]
                        try:
                            text = pytesseract.image_to_string(image, lang=lang)
                            if text.strip():
                                all_text.append(f"第{page_num}页内容:\n{text.strip()}\n")
                                success_count += 1
                        finally:
                            # 正确关闭和释放图片资源
                            image.close()
                            del image
                        
                        # 清理images列表
                        images.clear()
                        del images
                    
                    # 每处理5页强制垃圾回收一次
                    if page_num % 5 == 0:
                        gc.collect()
                        
                except Exception as e:
                    print(f"⚠️  第{page_num}页OCR识别失败: {str(e)}")
                    continue
            
            # 最终垃圾回收
            gc.collect()
            
            result = "\n".join(all_text)
            processing_time = time.time() - start_time
            print(f"✅ OCR完成: 成功识别 {success_count}/{total_pages} 页，耗时 {processing_time:.1f}秒")
            
            # 记录日志
            log_pdf_processing(
                file_path=file_path, method="Tesseract_OCR",
                page_count=total_pages, success_pages=success_count, char_count=len(result),
                processing_time=processing_time, status="success"
            )
            return result
            
        except TimeoutError as e:
            print(f"⏰ {str(e)}，降级为文本提取...")
            gc.collect()
            result = cls._fallback_to_fitz(file_path)
            log_pdf_processing(
                file_path=file_path, method="OCR->PyMuPDF(timeout)",
                page_count=total_pages, success_pages=success_count, char_count=len(result),
                processing_time=time.time()-start_time, status="timeout", error_msg=str(e)
            )
            return result
        except Exception as e:
            print(f"⚠️  OCR处理失败: {str(e)}，降级为文本提取...")
            gc.collect()
            result = cls._fallback_to_fitz(file_path)
            log_pdf_processing(
                file_path=file_path, method="OCR->PyMuPDF(error)",
                page_count=total_pages, success_pages=success_count, char_count=len(result),
                processing_time=time.time()-start_time, status="failed", error_msg=str(e)[:200]
            )
            return result
    
    @staticmethod
    def _get_pdf_page_count(file_path: str) -> int:
        """获取PDF总页数"""
        try:
            if fitz is not None:
                doc = fitz.open(file_path)
                count = len(doc)
                doc.close()
                return count
        except:
            pass
        
        # 备用方案：使用pdfinfo（如果pdf2image可用）
        try:
            from pdf2image.pdf2image import pdfinfo_from_path
            info = pdfinfo_from_path(file_path)
            return info.get("Pages", 0)
        except:
            pass
        
        return 0

    @classmethod
    def get_tabular_pdf_chunks(cls, file_path: str, max_token_len: int = 600, cover_content: int = 150) -> List[str]:
        """表格感知的分块管线"""
        if pdfplumber is None or partition_pdf is None:
            content = cls.read_pdf_ocr(file_path)
            return TextSplitter.get_chunk(content, max_token_len, cover_content)

        start_time = time.time()
        try:
            elements = partition_pdf(
                file_path,
                strategy="auto",
                chunking_strategy="by_title",
                extract_tables=True,
            )
            chunks = []
            total_chars = 0
            for element in elements:
                category = getattr(element, "category", None) or getattr(element, "type", None)
                text = getattr(element, "text", "") or ""
                total_chars += len(text)

                if category == "Table":
                    chunks.append(cls._process_table_element(element, text))
                else:
                    if text:
                        chunks.extend(TextSplitter.get_chunk(text, max_token_len, cover_content))

            if not chunks:
                raise ValueError("解析结果为空")
            
            # 记录日志
            log_pdf_processing(
                file_path=file_path, method="unstructured",
                page_count=len(elements), success_pages=len(elements), 
                char_count=total_chars, chunk_count=len(chunks),
                processing_time=time.time()-start_time, status="success"
            )
            return chunks

        except Exception as e:
            # 降级到OCR
            content = cls.read_pdf_ocr(file_path)
            return TextSplitter.get_chunk(content, max_token_len, cover_content)

    @staticmethod
    def _process_table_element(element, text):
        """处理表格元素"""
        table_html = None
        metadata = getattr(element, "metadata", None)
        if metadata and hasattr(metadata, "text_as_html"):
            table_html = getattr(metadata, "text_as_html", None)
        
        if table_html:
            return f"表格内容:\n{table_html}"
        return f"表格内容(预览): {text.replace('\n', ' ')[:200]}"

    @classmethod
    def _fallback_to_fitz(cls, file_path):
        text = cls.extract_text_with_fitz(file_path)
        if text.strip():
            print(f"✅ 文本提取完成，提取了 {len(text)} 个字符")
        else:
            print(f"⚠️  文本提取结果为空")
        return text

    @staticmethod
    def _cleanup_images(images):
        """安全清理图片资源"""
        if images:
            for img in images:
                try:
                    if hasattr(img, 'close'):
                        img.close()
                except:
                    pass
            images.clear()
            del images
            gc.collect()

class FileManager:
    """文件操作管理"""
    
    @staticmethod
    def get_files(path: str) -> List[str]:
        file_list = []
        for filepath, _, filenames in os.walk(path):
            for filename in filenames:
                if filename.endswith((".md", ".txt", ".pdf")):
                    file_list.append(os.path.join(filepath, filename))
        return file_list

    @staticmethod
    def get_file_id(file_path: str) -> str:
        try:
            stat = os.stat(file_path)
            return hashlib.md5(f"{file_path}:{stat.st_mtime}:{stat.st_size}".encode()).hexdigest()
        except:
            return hashlib.md5(file_path.encode()).hexdigest()

class CheckpointManager:
    """检查点管理"""

    def __init__(self, checkpoint_dir: str = None):
        if checkpoint_dir is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            checkpoint_dir = os.path.join(base_dir, "storage")
        
        os.makedirs(checkpoint_dir, exist_ok=True)
        self.checkpoint_file = os.path.join(checkpoint_dir, "ocr_checkpoint.json")
        self.docs_temp_file = os.path.join(checkpoint_dir, "ocr_docs_temp.jsonl")

    def load_checkpoint(self) -> Tuple[set, List[str]]:
        processed_files = set()
        docs = []
        
        if os.path.exists(self.checkpoint_file) and os.path.exists(self.docs_temp_file):
            try:
                print("📂 发现检查点文件，尝试恢复进度...")
                with open(self.checkpoint_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    processed_files = set(data.get("processed_files", []))
                    print(f"   已处理文件数: {len(processed_files)}")
                
                print(f"   正在加载已处理的文档块...")
                with open(self.docs_temp_file, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.strip():
                            docs.append(json.loads(line)["content"])
                print(f"   ✅ 恢复完成: {len(docs)} 个文档块")
            except Exception as e:
                print(f"   ⚠️  恢复检查点失败: {str(e)}，将从头开始...")
                return set(), []
        return processed_files, docs

    def save_checkpoint(self, processed_files: set, docs: list):
        with open(self.checkpoint_file, "w", encoding="utf-8") as f:
            json.dump({
                "processed_files": list(processed_files),
                "processed_count": len(processed_files),
                "docs_count": len(docs),
            }, f, ensure_ascii=False, indent=2)
        
        with open(self.docs_temp_file, "w", encoding="utf-8") as f:
            for doc in docs:
                json.dump({"content": doc}, f, ensure_ascii=False)
                f.write("\n")
        print(f"💾 检查点已保存 ({len(processed_files)} 个文件已处理)")

    def cleanup(self):
        print("🧹 所有文件处理完成，清理检查点文件...")
        try:
            if os.path.exists(self.checkpoint_file): os.remove(self.checkpoint_file)
            if os.path.exists(self.docs_temp_file): os.remove(self.docs_temp_file)
        except Exception as e:
            print(f"   ⚠️  清理检查点失败: {str(e)}")

class ReadFiles:
    """
    全OCR版本的文件读取类（Facade）
    协调各模块完成文件读取和处理
    """

    def __init__(self, path: str) -> None:
        self._path = path
        self.file_list = FileManager.get_files(path)

    def get_content(self, max_token_len: int = 600, cover_content: int = 150, checkpoint_dir: str = None, resume: bool = True):
        checkpoint_mgr = CheckpointManager(checkpoint_dir)
        processed_files, docs = checkpoint_mgr.load_checkpoint() if resume else (set(), [])
        
        # 过滤文件
        remaining_files = []
        skipped = 0
        for file in self.file_list:
            fid = FileManager.get_file_id(file)
            if fid not in processed_files:
                remaining_files.append((file, fid))
            else:
                skipped += 1
        
        if skipped > 0: print(f"⏭️  跳过 {skipped} 个已处理的文件")
        print(f"📝 剩余待处理: {len(remaining_files)} 个文件")

        processed_count = 0
        save_interval = 10

        for idx, (file, file_id) in enumerate(tqdm(remaining_files, desc="处理文件", initial=len(processed_files), total=len(self.file_list)), start=len(processed_files)):
            file_start_time = time.time()
            try:
                # 特殊处理第92个PDF
                file_index = len(processed_files) + processed_count + 1
                is_special_case = file.lower().endswith(".pdf") and file_index == 92
                
                if is_special_case:
                    print(f"📌 检测到第92个文件，强制使用PyMuPDF: {os.path.basename(file)}")
                    content = PDFProcessor.extract_text_with_fitz(file, log_result=True)
                    if content.strip(): print(f"✅ PyMuPDF提取完成，{len(content)} 字符")
                    chunk_content = TextSplitter.get_chunk(content, max_token_len, cover_content)
                
                elif file.lower().endswith(".pdf") and pdfplumber and partition_pdf:
                    chunk_content = PDFProcessor.get_tabular_pdf_chunks(file, max_token_len, cover_content)
                
                else:
                    content = self._read_file_content(file)
                    chunk_content = TextSplitter.get_chunk(content, max_token_len, cover_content)

                docs.extend(chunk_content)
                processed_files.add(file_id)
                processed_count += 1

                if resume and processed_count % save_interval == 0:
                    checkpoint_mgr.save_checkpoint(processed_files, docs)

            except Exception as e:
                print(f"\n⚠️  警告：文件 {os.path.basename(file)} 处理失败: {str(e)[:100]}")
                # 记录失败日志
                if file.lower().endswith(".pdf"):
                    log_pdf_processing(
                        file_path=file, method="unknown",
                        page_count=0, success_pages=0, char_count=0,
                        processing_time=time.time()-file_start_time, 
                        status="failed", error_msg=str(e)[:200]
                    )
                continue

        if resume:
            checkpoint_mgr.save_checkpoint(processed_files, docs)
        
        if len(processed_files) == len(self.file_list):
            checkpoint_mgr.cleanup()

        return docs

    def _read_file_content(self, file_path: str) -> str:
        if file_path.endswith(".pdf"):
            return PDFProcessor.read_pdf_ocr(file_path)
        elif file_path.endswith(".md"):
            return self.read_markdown(file_path)
        elif file_path.endswith(".txt"):
            with open(file_path, "r", encoding="utf-8") as f: return f.read()
        raise ValueError(f"Unsupported file type: {file_path}")

    # 保留原有静态方法以兼容旧接口（如果还有外部调用）
    @classmethod
    def get_chunk(cls, text, max_token_len=600, cover_content=150):
        return TextSplitter.get_chunk(text, max_token_len, cover_content)

    @classmethod
    def read_markdown(cls, file_path: str):
        with open(file_path, "r", encoding="utf-8") as file:
            md_text = file.read()
            html_text = markdown.markdown(md_text)
            soup = BeautifulSoup(html_text, "html.parser")
            plain_text = soup.get_text()
            return re.sub(r"http\S+", "", plain_text)
    
    # 代理方法，兼容旧代码
    @classmethod
    def read_pdf_ocr(cls, *args, **kwargs):
        return PDFProcessor.read_pdf_ocr(*args, **kwargs)

    @classmethod
    def _extract_text_with_fitz(cls, file_path):
        return PDFProcessor.extract_text_with_fitz(file_path)

class Documents:
    """获取已分好类的json格式文档"""
    def __init__(self, path: str = "") -> None:
        self.path = path

    def get_content(self):
        with open(self.path, mode="r", encoding="utf-8") as f:
            content = json.load(f)
        return content
