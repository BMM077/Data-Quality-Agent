from __future__ import annotations
import io
import pandas as pd
from loguru import logger

class ExcelParser:
    def parse_bytes(self, data: bytes, filename: str = "") -> pd.DataFrame:
        fname = filename.lower()
        try:
            if fname.endswith(".csv"):
                df = pd.read_csv(io.BytesIO(data))
            else:
                xl   = pd.ExcelFile(io.BytesIO(data))
                name = next((s for s in xl.sheet_names if s.lower() in {"report","sheet1","data"}), xl.sheet_names[0])
                df   = pd.read_excel(io.BytesIO(data), sheet_name=name)
            df.columns = [str(c).strip() for c in df.columns]
            logger.info(f"Parsed {len(df)} rows x {len(df.columns)} cols")
            return df
        except Exception as e:
            raise ValueError(f"Failed to parse file: {e}") from e
