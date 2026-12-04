from typing import Literal

from pydantic import BaseModel, Field


class Turn(BaseModel):
    """One earlier message in the conversation, as plain text; never treated as data."""

    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)
