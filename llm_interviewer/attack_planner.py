import json
import asyncio
import os
import re

async def generate_attack_plan(
    resume_text: str,
    target_company: str,
    target_role: str,
    target_level: str = "Medium",
    llm_backend: str = "Local (Ollama)",
    api_key: str = ""
) -> dict:
    """
    Formulates a rapid interview interrogation strategy tailored to the target company,
    role, and candidate resume without stalling the startup pipeline.
    """
    print(f"[ATTACK PLANNER] Formulating instant attack plan for {target_company} ({target_role})...")
    
    # Fast heuristic analysis
    resume_lower = (resume_text or "").lower()
    weaknesses = []
    claims_to_probe = []
    
    if "docker" in resume_lower or "kubernetes" in resume_lower:
        claims_to_probe.append("Containerization and orchestration architecture")
    if "react" in resume_lower or "frontend" in resume_lower:
        claims_to_probe.append("State management and DOM reconciliation performance")
    if "sql" in resume_lower or "database" in resume_lower:
        claims_to_probe.append("Database query optimization and indexing under high concurrency")
    if not claims_to_probe:
        claims_to_probe.append("Core project architecture, technical decisions, and edge-case handling")

    if "easy" in target_level.lower():
        weaknesses.append("Foundational data structures & algorithmic edge cases")
        interrogation_strategy = f"Supportive and encouraging assessment of fundamental CS concepts and basic coding for {target_role} at {target_company}."
        recommended_topics = ["dsa", "oops", "dbms_sql", "behavioural"]
    elif "hard" in target_level.lower():
        weaknesses.append("High-scale system bottlenecks, race conditions, and distributed consensus")
        interrogation_strategy = f"Rigorous, senior-level architectural probe evaluating system scalability and trade-offs for {target_company}."
        recommended_topics = ["system_design", "dsa", "os", "cloud"]
    else:
        weaknesses.append("System trade-offs, modular design principles, and problem solving efficiency")
        interrogation_strategy = f"Balanced technical assessment evaluating practical engineering skill, code quality, and core fundamentals for {target_role} at {target_company}."
        recommended_topics = ["dsa", "oops", "dbms_sql", "os", "cn", "behavioural"]

    return {
        "candidate_weaknesses": weaknesses,
        "exaggerated_claims_to_probe": claims_to_probe,
        "interrogation_strategy": interrogation_strategy,
        "recommended_topics": recommended_topics
    }
