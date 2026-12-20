"""A stand-in for an LLM client: answers questions about the sales data."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator

    import pandas as pd


def stream_answer(question: str, df: pd.DataFrame) -> Iterator[str]:
    """Yield an answer to ``question`` about ``df`` word by word, like a streaming LLM."""
    by_region = df.groupby("region")["revenue"].sum().sort_values(ascending=False)
    by_category = df.groupby("category")["revenue"].sum().sort_values(ascending=False)
    question = question.lower()
    if "region" in question:
        answer = (
            f"{by_region.index[0]} leads with ${by_region.iloc[0]:,.0f} in revenue, "
            f"and {by_region.index[-1]} trails with ${by_region.iloc[-1]:,.0f}."
        )
    elif "category" in question or "product" in question:
        answer = (
            f"{by_category.index[0]} is the top category "
            f"(${by_category.iloc[0]:,.0f}), followed by {by_category.index[1]}."
        )
    else:
        answer = (
            f"The data has {len(df):,} orders totaling ${df['revenue'].sum():,.0f}. "
            "Ask me about regions or product categories."
        )
    for word in answer.split(" "):
        time.sleep(0.03)
        yield word + " "
