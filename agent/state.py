"""Shared state of the LangGraph agent."""

import operator
from typing import Annotated, TypedDict

from langgraph.graph.message import add_messages

MAX_ITERATIONS = 5


class AgentState(TypedDict):
    # Full conversation: user messages, AI messages (incl. tool calls), tool results.
    messages: Annotated[list, add_messages]
    # Number of tool actions executed for the CURRENT user question (0..MAX_ITERATIONS).
    iteration: int
    # One entry per executed action: iteration, reasoning, action, input, output.
    tool_log: Annotated[list, operator.add]
