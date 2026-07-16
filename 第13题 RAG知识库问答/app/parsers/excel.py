from app.parsers.base import BaseParser, ParsedDocument, ParsedPage


class ExcelParser(BaseParser):
    def parse(self, file_path: str) -> ParsedDocument:
        import pandas as pd

        doc = ParsedDocument()
        xl = pd.ExcelFile(file_path)

        for sheet_num, sheet_name in enumerate(xl.sheet_names, start=1):
            df = xl.parse(sheet_name, dtype=str)
            df = df.dropna(how="all").fillna("")
            if df.empty:
                continue

            lines = [f"【表格：{sheet_name}】"]
            # 表头
            lines.append(" | ".join(str(c) for c in df.columns))
            lines.append("-" * 40)
            # 数据行
            for _, row in df.iterrows():
                row_text = " | ".join(str(v) for v in row.values)
                lines.append(row_text)

            content = self.clean_text("\n".join(lines))
            if content:
                doc.pages.append(ParsedPage(page_num=sheet_num, content=content))

        return doc


class CSVParser(BaseParser):
    def parse(self, file_path: str) -> ParsedDocument:
        import pandas as pd

        doc = ParsedDocument()
        try:
            df = pd.read_csv(file_path, dtype=str, encoding="utf-8")
        except UnicodeDecodeError:
            df = pd.read_csv(file_path, dtype=str, encoding="gbk")

        df = df.dropna(how="all").fillna("")
        lines = [" | ".join(str(c) for c in df.columns), "-" * 40]
        for _, row in df.iterrows():
            lines.append(" | ".join(str(v) for v in row.values))

        content = self.clean_text("\n".join(lines))
        if content:
            doc.pages.append(ParsedPage(page_num=1, content=content))
        return doc
