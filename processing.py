from __future__ import annotations

import joblib
import numpy as np
import pandas as pd
import config

CAT_COLUMNS = [
    "MV301", "MV302", "MV304",
    "P101", "P102", "P203", "P205", "P206",
    "P301", "P302", "P401", "P402", "P403", "P404",
    "P501", "P502", "P601", "P602", "P603",
    "UV401",
]

ZERO_VAR_COLS = ["P401", "P404", "P502", "P601", "P603"]

MISSING_COLS_TO_DROP = [
    "MV101", "AIT201", "MV201", "P201", "P202", "P204", "MV303"
]


class ScadaPreprocessor:
    def __init__(self, preprocessor_path: str = config.PREPROCESSOR_PATH, rolling_window: int = config.ROLLING_WINDOW):
        self.pipeline = joblib.load(preprocessor_path)
        self.rolling_window = rolling_window
        self.cat_columns_updated = [col for col in CAT_COLUMNS if col not in ZERO_VAR_COLS]

    def preprocess(self, raw_df: pd.DataFrame) -> np.ndarray:
        if raw_df.empty:
            raise ValueError("Input dataframe is empty")

        df = raw_df.copy()
        df.columns = df.columns.str.strip()

        for col in ("time", "Timestamp", "Normal/Attack"):
            if col in df.columns:
                df = df.drop(columns=[col])

        existing_missing = [col for col in MISSING_COLS_TO_DROP if col in df.columns]
        if existing_missing:
            df = df.drop(columns=existing_missing)

        existing_drop = [col for col in ZERO_VAR_COLS if col in df.columns]
        if existing_drop:
            df = df.drop(columns=existing_drop)

        continuous_cols = [col for col in df.columns if col not in self.cat_columns_updated]
        for col in continuous_cols:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype(np.float32)
            df[col] = df[col].rolling(window=self.rolling_window, min_periods=1).mean()

        for col in self.cat_columns_updated:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(np.int64)

        df = df.ffill().bfill().fillna(0)
        transformed = self.pipeline.transform(df).astype(np.float32)
        return transformed
