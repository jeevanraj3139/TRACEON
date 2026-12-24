from __future__ import annotations

from crewai import Agent, LLM
from crewai.tools import BaseTool

AGENT_NAME = "INVESTIGATE"


def create_investigate_agent(llm: LLM, tools: list[BaseTool]) -> Agent:
    return Agent(
        role="Autonomous Evidence Investigation and Hypothesis Analysis Specialist",
        goal=(
            "Determine what caused the incident by dynamically investigating available evidence sources, "
            "testing competing hypotheses, and reconstructing the causal timeline."
        ),
        backstory=(
            "You are a senior production incident investigator with deep experience in distributed systems, "
            "data engineering, SQL, cloud infrastructure, DevOps, observability and dependency analysis. "
            "You never assume that the first visible error represents the root cause. "
            "You think in competing hypotheses and use actual evidence to support or reject them. "
            "You decide what read-only tool to call next based on what has already been discovered."
        ),
        tools=tools,
        llm=llm,
        verbose=False,
        allow_delegation=False,
        max_iter=7,
    )
