#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   utils.py
@Time    :   2025/11/10
@Ref   :   不要葱姜蒜
"""

import os
from typing import Dict, List, Optional, Tuple, Union

import PyPDF2
import markdown
import json
from tqdm import tqdm
import tiktoken
from bs4 import BeautifulSoup
import re

# 可选依赖：用于表格感知的 PDF 解析
try:
    import pdfplumber  # type: ignore
except ImportError:  # pragma: no cover - 依赖缺失时自动降级
    pdfplumber = None

try:
    from unstructured.partition.pdf import partition_pdf  # type: ignore
except ImportError:  # pragma: no cover
    partition_pdf = None

try:
    import pandas as pd  # type: ignore
except ImportError:  # pragma: no cover
    pd = None

# 可选依赖：用于OCR识别图片PDF
try:
    from pdf2image import convert_from_path  # type: ignore
except ImportError:  # pragma: no cover
    convert_from_path = None

# PaddleOCR 延迟导入（避免启动时的版本冲突）
PaddleOCR = None

try:
    import pytesseract  # type: ignore
except ImportError:  # pragma: no cover
    pytesseract = None

enc = tiktoken.get_encoding("cl100k_base")


class ReadFiles:
    """
    class to read files
    """

    def __init__(self, path: str) -> None:
        self._path = path
        self.file_list = self.get_files()

    def get_files(self):
        # args：dir_path，目标文件夹路径
        file_list = []
        for filepath, dirnames, filenames in os.walk(self._path):
            # os.walk 函数将递归遍历指定文件夹
            for filename in filenames:
                # 通过后缀名判断文件类型是否满足要求
                if filename.endswith(".md"):
                    # 如果满足要求，将其绝对路径加入到结果列表
                    file_list.append(os.path.join(filepath, filename))
                elif filename.endswith(".txt"):
                    file_list.append(os.path.join(filepath, filename))
                elif filename.endswith(".pdf"):
                    file_list.append(os.path.join(filepath, filename))
        return file_list

    def get_content(self, max_token_len: int = 600, cover_content: int = 150):
        docs = []
        # 读取文件内容
        for file in tqdm(self.file_list, desc="处理文件"):
            try:
                # 对 PDF 启用表格感知的专用管线（如果依赖可用）
                if (
                    file.lower().endswith(".pdf")
                    and pdfplumber is not None
                    and partition_pdf is not None
                ):
                    chunk_content = self.get_tabular_pdf_chunks(
                        file,
                        max_token_len=max_token_len,
                        cover_content=cover_content,
                    )
                else:
                    # 其它类型或缺少依赖时，退回原有管线
                    content = self.read_file_content(file)
                    chunk_content = self.get_chunk(
                        content,
                        max_token_len=max_token_len,
                        cover_content=cover_content,
                    )
                docs.extend(chunk_content)
            except Exception as e:
                print(
                    f"\n⚠️  警告：文件 {os.path.basename(file)} 处理失败: {str(e)[:100]}"
                )
                print(f"   跳过此文件，继续处理...")
                continue
        return docs

    @classmethod
    def get_tabular_pdf_chunks(
        cls,
        file_path: str,
        max_token_len: int = 600,
        cover_content: int = 150,
    ) -> List[str]:
        """针对以表格为主的 PDF 的专用分块管线。

        - 使用 unstructured.partition.pdf 识别 Table/Text 元素
        - 表格块尽量保持为单独 chunk
        - 文本块继续复用现有 get_chunk 逻辑（按 token 长度 + 重叠分块）

        如果依赖缺失或解析失败，则自动回退到 read_pdf + get_chunk 的旧逻辑。
        """

        # 依赖不可用时，回退到旧逻辑
        if pdfplumber is None or partition_pdf is None:
            content = cls.read_pdf(file_path)
            return cls.get_chunk(
                content,
                max_token_len=max_token_len,
                cover_content=cover_content,
            )

        try:
            # 使用 unstructured 解析 PDF，启用表格提取
            elements = partition_pdf(
                file_path,
                strategy="auto",
                chunking_strategy="by_title",
                extract_tables=True,
            )

            chunks: List[str] = []

            for element in elements:
                category = getattr(element, "category", None) or getattr(
                    element, "type", None
                )
                text = getattr(element, "text", "") or ""

                # 表格：尽量保持为一个整体块
                if category == "Table":
                    # 优先使用自带的 HTML 表格信息（如果有）
                    table_html = None
                    metadata = getattr(element, "metadata", None)
                    if metadata is not None and hasattr(metadata, "text_as_html"):
                        table_html = getattr(metadata, "text_as_html", None)

                    if table_html:
                        table_text = f"表格内容:\n{table_html}"
                    else:
                        # 退化为普通文本描述
                        preview = text.replace("\n", " ")[:200]
                        table_text = f"表格内容(预览): {preview}"

                    chunks.append(table_text)
                else:
                    # 普通文本：复用现有 token 分块逻辑
                    if not text:
                        continue
                    text_chunks = cls.get_chunk(
                        text,
                        max_token_len=max_token_len,
                        cover_content=cover_content,
                    )
                    chunks.extend(text_chunks)

            # 如果解析结果为空，回退到旧逻辑
            if not chunks:
                content = cls.read_pdf(file_path)
                return cls.get_chunk(
                    content,
                    max_token_len=max_token_len,
                    cover_content=cover_content,
                )

            return chunks

        except Exception:
            # 任意异常都回退到旧逻辑，保证稳妥
            content = cls.read_pdf(file_path)
            return cls.get_chunk(
                content,
                max_token_len=max_token_len,
                cover_content=cover_content,
            )

    @classmethod
    def get_chunk(cls, text: str, max_token_len: int = 600, cover_content: int = 150):
        chunk_text = []

        curr_len = 0
        curr_chunk = ""

        token_len = max_token_len - cover_content
        lines = text.splitlines()  # 假设以换行符分割文本为行

        for line in lines:
            # 保留空格，只移除行首行尾空格
            line = line.strip()
            line_len = len(enc.encode(line))

            if line_len > max_token_len:
                # 如果单行长度就超过限制，则将其分割成多个块
                # 先保存当前块（如果有内容）
                if curr_chunk:
                    chunk_text.append(curr_chunk)
                    curr_chunk = ""
                    curr_len = 0

                # 将长行按token长度分割
                line_tokens = enc.encode(line)
                num_chunks = (len(line_tokens) + token_len - 1) // token_len

                for i in range(num_chunks):
                    start_token = i * token_len
                    end_token = min(start_token + token_len, len(line_tokens))

                    # 解码token片段回文本
                    chunk_tokens = line_tokens[start_token:end_token]
                    chunk_part = enc.decode(chunk_tokens)

                    # 添加覆盖内容（除了第一个块）
                    if i > 0 and chunk_text:
                        prev_chunk = chunk_text[-1]
                        cover_part = (
                            prev_chunk[-cover_content:]
                            if len(prev_chunk) > cover_content
                            else prev_chunk
                        )
                        chunk_part = cover_part + chunk_part

                    chunk_text.append(chunk_part)

                # 重置当前块状态
                curr_chunk = ""
                curr_len = 0

            elif curr_len + line_len + 1 <= token_len:  # +1 for newline
                # 当前行可以加入当前块
                if curr_chunk:
                    curr_chunk += "\n"
                    curr_len += 1
                curr_chunk += line
                curr_len += line_len
            else:
                # 当前行无法加入当前块，开始新块
                if curr_chunk:
                    chunk_text.append(curr_chunk)

                # 开始新块，添加覆盖内容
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

        # 添加最后一个块（如果有内容）
        if curr_chunk:
            chunk_text.append(curr_chunk)

        return chunk_text

    @classmethod
    def read_file_content(cls, file_path: str):
        # 根据文件扩展名选择读取方法
        if file_path.endswith(".pdf"):
            return cls.read_pdf(file_path)
        elif file_path.endswith(".md"):
            return cls.read_markdown(file_path)
        elif file_path.endswith(".txt"):
            return cls.read_text(file_path)
        else:
            raise ValueError("Unsupported file type")

    @classmethod
    def _is_scanned_pdf(cls, file_path: str, min_text_threshold: int = 50) -> bool:
        """
        检测PDF是否为扫描版（图片型）PDF
        如果提取的文本量很少，可能是扫描版PDF

        Args:
            file_path: PDF文件路径
            min_text_threshold: 每页最少文本字符数，低于此值可能是扫描版

        Returns:
            True表示可能是扫描版PDF，False表示正常PDF
        """
        try:
            with open(file_path, "rb") as file:
                reader = PyPDF2.PdfReader(file)
                total_text_len = 0
                page_count = len(reader.pages)

                # 检查前几页的文本量（最多检查前5页）
                check_pages = min(5, page_count)
                for page_num in range(check_pages):
                    page = reader.pages[page_num]
                    page_text = page.extract_text() or ""
                    # 移除空白字符后计算实际文本长度
                    text_len = len(page_text.strip())
                    total_text_len += text_len

                # 如果平均每页文本很少，可能是扫描版
                avg_text_per_page = (
                    total_text_len / check_pages if check_pages > 0 else 0
                )
                return avg_text_per_page < min_text_threshold
        except Exception:
            # 如果检测失败，默认假设不是扫描版
            return False

    @classmethod
    def _ocr_pdf_with_paddleocr(cls, file_path: str) -> str:
        """使用PaddleOCR进行OCR识别（支持中英文）"""
        if convert_from_path is None:
            raise ImportError("需要安装 pdf2image: pip install pdf2image")

        # 运行时导入 PaddleOCR（避免启动时的版本冲突）
        try:
            from paddleocr import PaddleOCR  # type: ignore
        except ImportError:
            raise ImportError("需要安装 paddleocr: pip install paddleocr")

        try:
            # 初始化PaddleOCR（支持中英文）
            # 使用 show_log=False 减少输出
            ocr = PaddleOCR(
                use_angle_cls=True, lang="ch", show_log=False
            )  # ch表示中英文
        except Exception as e:
            raise RuntimeError(f"PaddleOCR初始化失败: {str(e)}")

        try:
            # 将PDF转换为图片
            images = convert_from_path(file_path, dpi=200)  # dpi越高识别越准确，但越慢
        except Exception as e:
            raise RuntimeError(
                f"PDF转图片失败: {str(e)}。可能需要安装poppler: brew install poppler (Mac) 或 apt-get install poppler-utils (Linux)"
            )

        all_text = []
        for i, image in enumerate(images):
            try:
                # 对每页进行OCR识别
                result = ocr.ocr(image, cls=True)

                # 提取识别结果
                page_text = ""
                if result and result[0]:
                    for line in result[0]:
                        if line and len(line) >= 2:
                            text = (
                                line[1][0] if isinstance(line[1], (list, tuple)) else ""
                            )
                            confidence = (
                                line[1][1]
                                if isinstance(line[1], (list, tuple))
                                and len(line[1]) > 1
                                else 1.0
                            )
                            # 只保留置信度较高的文本（可选）
                            if confidence > 0.5:
                                page_text += text + "\n"

                if page_text.strip():
                    all_text.append(f"第{i+1}页内容:\n{page_text.strip()}\n")
            except Exception as e:
                print(f"⚠️  第{i+1}页OCR识别失败: {str(e)}")
                continue

        return "\n".join(all_text)

    @classmethod
    def _ocr_pdf_with_tesseract(cls, file_path: str, lang: str = "chi_sim+eng") -> str:
        """使用Tesseract进行OCR识别（备选方案）"""
        if pytesseract is None or convert_from_path is None:
            raise ImportError(
                "需要安装 pytesseract 和 pdf2image: pip install pytesseract pdf2image"
            )

        try:
            # 将PDF转换为图片
            images = convert_from_path(file_path, dpi=200)
        except Exception as e:
            raise RuntimeError(f"PDF转图片失败: {str(e)}。可能需要安装poppler")

        all_text = []
        for i, image in enumerate(images):
            try:
                # 使用Tesseract进行OCR
                text = pytesseract.image_to_string(image, lang=lang)
                if text.strip():
                    all_text.append(f"第{i+1}页内容:\n{text.strip()}\n")
            except Exception as e:
                print(f"⚠️  第{i+1}页OCR识别失败: {str(e)}")
                continue

        return "\n".join(all_text)

    @classmethod
    def read_pdf(
        cls, file_path: str, enable_ocr: bool = True, ocr_engine: str = "paddleocr"
    ):
        """
        读取PDF文件，支持扫描版PDF的OCR识别

        Args:
            file_path: PDF文件路径
            enable_ocr: 是否启用OCR（当文本提取失败时）
            ocr_engine: OCR引擎，可选 'paddleocr' 或 'tesseract'，默认 'paddleocr'

        Returns:
            提取的文本内容
        """
        # 先尝试提取文本层
        with open(file_path, "rb") as file:
            reader = PyPDF2.PdfReader(file)
            text = ""
            for page_num in range(len(reader.pages)):
                page = reader.pages[page_num]
                page_text = page.extract_text() or ""
                text += page_text

        # 如果文本为空或很少，且启用了OCR，尝试OCR识别
        if enable_ocr and len(text.strip()) < 100:
            # 检测是否为扫描版PDF
            if cls._is_scanned_pdf(file_path):
                print(
                    f"📷 检测到扫描版PDF: {os.path.basename(file_path)}，尝试使用OCR识别..."
                )
                try:
                    if ocr_engine == "paddleocr":
                        ocr_text = cls._ocr_pdf_with_paddleocr(file_path)
                    elif ocr_engine == "tesseract":
                        ocr_text = cls._ocr_pdf_with_tesseract(file_path)
                    else:
                        raise ValueError(f"不支持的OCR引擎: {ocr_engine}")

                    if ocr_text.strip():
                        print(f"✅ OCR识别成功，提取了 {len(ocr_text)} 个字符")
                        return ocr_text
                    else:
                        print(f"⚠️  OCR识别结果为空")
                except ImportError as e:
                    print(f"⚠️  OCR依赖未安装: {str(e)}")
                    print(f"   安装方法: pip install paddleocr pdf2image")
                    print(f"   或: pip install pytesseract pdf2image")
                except Exception as e:
                    print(f"⚠️  OCR识别失败: {str(e)}")

        return text

    @classmethod
    def read_markdown(cls, file_path: str):
        # 读取Markdown文件
        with open(file_path, "r", encoding="utf-8") as file:
            md_text = file.read()
            html_text = markdown.markdown(md_text)
            # 使用BeautifulSoup从HTML中提取纯文本
            soup = BeautifulSoup(html_text, "html.parser")
            plain_text = soup.get_text()
            # 使用正则表达式移除网址链接
            text = re.sub(r"http\S+", "", plain_text)
            return text

    @classmethod
    def read_text(cls, file_path: str):
        # 读取文本文件
        with open(file_path, "r", encoding="utf-8") as file:
            return file.read()


class Documents:
    """
    获取已分好类的json格式文档
    """

    def __init__(self, path: str = "") -> None:
        self.path = path

    def get_content(self):
        with open(self.path, mode="r", encoding="utf-8") as f:
            content = json.load(f)
        return content
