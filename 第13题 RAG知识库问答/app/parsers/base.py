from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class ParsedPage:
    page_num: int
    content: str


@dataclass
class ParsedDocument:
    pages: List[ParsedPage] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    @property
    def full_text(self) -> str:
        return "\n\n".join(p.content for p in self.pages if p.content.strip())


class BaseParser(ABC):
    @abstractmethod
    def parse(self, file_path: str) -> ParsedDocument:
        pass

    @staticmethod
    def clean_text(text: str) -> str:
        import ftfy
        import re
        text = ftfy.fix_text(text)
        # 去除连续空行
        text = re.sub(r"\n{3,}", "\n\n", text)
        # 去除行首尾空白
        lines = [line.strip() for line in text.splitlines()]
        # 过滤纯空行聚集
        text = "\n".join(lines)
        return text.strip()
