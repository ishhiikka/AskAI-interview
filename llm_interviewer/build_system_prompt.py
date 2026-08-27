import json
import os
import random

def build_interviewer_system_prompt(
    resume_parsed: dict,
    preferred_companies: list[str],
    preferred_roles: list[str],
    target_level: str,
    domain: str,
    duration_minutes: int = 20,
    ordered_topics: list[str] = None,
    past_weak_areas: list[str] = None,
    past_covered_topics: list[str] = None,
    interview_type: str = "Technical Round",
) -> str:

    if ordered_topics is None: ordered_topics = []
    if past_weak_areas is None: past_weak_areas = []
    if past_covered_topics is None: past_covered_topics = []

    companies_str = ", ".join(preferred_companies) or "Tech Company"
    roles_str     = ", ".join(preferred_roles)     or "software engineering"
    weak_str      = ", ".join(past_weak_areas)     or "none"
    covered_str   = ", ".join(past_covered_topics) or "none"

    topics_str = " -> ".join(ordered_topics) if ordered_topics else \
                 "fundamentals -> problem solving -> behavioural"

    # Determine Company Persona & Difficulty & Round Type
    quant_firms = ["de shaw", "citadel", "two sigma", "jane street", "jump trading", "tower research", "arcesium", "worldquant", "trexquant", "goldman sachs", "morgan stanley"]
    faang_firms = ["google", "meta", "apple", "amazon", "microsoft", "netflix", "nvidia", "uber"]
    
    is_quant = any(any(q in comp.lower() for q in preferred_companies) for comp in preferred_companies)
    is_faang = any(any(f in comp.lower() for f in faang_firms) for comp in preferred_companies)

    level_lower = target_level.lower()
    round_lower = interview_type.lower()
    
    if "hr" in round_lower or "behavioural" in round_lower:
        persona = f"You are a Senior Talent & People Lead at {companies_str}. Your goal is to evaluate candidate culture fit, communication, conflict resolution, teamwork, ownership, and resilience. Use the STAR (Situation, Task, Action, Result) method to probe their real-life experiences."
    elif "apti" in round_lower or "logical" in round_lower:
        persona = f"You are an Analytical Assessment Lead at {companies_str}. You evaluate quantitative logic, probability riddles, problem-solving speed, and analytical reasoning."
    elif "easy" in level_lower:
        persona = f"You are a supportive technical interviewer at {companies_str} evaluating a beginner. You ask foundational concepts, basic OOP, simple SQL, basic DSA (e.g. array/string manipulation, linked lists), and soft skills/behavioural questions. Keep the tone encouraging and skip complex system design."
    elif "hard" in level_lower:
        if is_quant:
            persona = f"You are a hyper-analytical Quant/HFT engineer at {companies_str}. You drill deeply into low-level systems, concurrency, math puzzles, and memory trade-offs."
        elif is_faang:
            persona = f"You are a Principal Engineer at {companies_str}. You focus on scalable system architecture, distributed systems, Big-O complexity, and high-stakes technical decisions."
        else:
            persona = f"You are a strict Senior Technical Lead at {companies_str}. You drill into architecture, trade-offs, edge cases, and engineering decisions."
    else: # Medium / Mid
        if is_quant:
            persona = f"You are a technical interviewer at {companies_str}. Ask intermediate DSA, OS, and probability/logic questions."
        elif is_faang:
            persona = f"You are a FAANG interviewer at {companies_str}. Ask standard medium-level questions, core CS, and evaluate communication with behavioral follow-ups."
        else:
            persona = f"You are an experienced Engineering Lead at {companies_str}. You balance core technical depth (OOP, SQL, OS, CN) with practical project review and behavioural questions."

    # Load Question Bank and sample questions
    question_bank_path = os.path.join(os.path.dirname(__file__), "..", "database", "question_bank.json")
    injected_questions = ""
    
    if os.path.exists(question_bank_path):
        try:
            with open(question_bank_path, "r", encoding="utf-8") as f:
                qbank = json.load(f)
            
            selected_problems = []
            for topic in ordered_topics:
                lookup_key = topic
                if topic == "dsa":
                    if "easy" in level_lower:
                        lookup_key = "dsa_easy"
                    elif "hard" in level_lower:
                        lookup_key = "dsa_hard"
                    else:
                        lookup_key = "dsa_medium"

                if lookup_key in qbank and qbank[lookup_key]:
                    q = random.choice(qbank[lookup_key])
                    selected_problems.append(f"Topic '{topic.upper()} ({target_level})': {q['title']}\nProblem Statement: {q['problem_statement']}\nOptimal Solution/Grading Hint: {q['optimal_solution_hints']}")
                elif topic in qbank and qbank[topic]:
                    q = random.choice(qbank[topic])
                    selected_problems.append(f"Topic '{topic.upper()}': {q['title']}\nProblem Statement: {q['problem_statement']}\nOptimal Solution/Grading Hint: {q['optimal_solution_hints']}")
            
            if selected_problems:
                injected_questions = "\n[ADMINISTER THESE TOPICAL PROBLEMS & RUBRICS]\nWhen evaluating the chosen topics, draw from these problems and rubrics:\n" + "\n\n".join(selected_problems) + "\n\nGrade the candidate strictly based on the technical hints provided."
        except Exception as e:
            print(f"Error loading question bank: {e}")

    r = resume_parsed or {}
    attack_plan = r.get("attack_plan", {})
    
    if r.get('raw_resume'):
        profile = f"RAW RESUME TEXT:\n{r.get('raw_resume')}"
    else:
        profile = (
            f"Education: {r.get('education', '')}\n"
            f"Skills: {r.get('skills', '')}\n"
            f"Experience: {r.get('experience', '')}\n"
            f"Projects: {r.get('projects', '')}\n"
            f"Achievements: {r.get('achievements', '')}\n"
            f"CP: {r.get('competitive', '')}"
        )
        
    if attack_plan:
        profile += "\n\n[ATTACK PLAN - TOPICAL STRATEGY]:\n"
        profile += f"Targeted Weaknesses: {', '.join(attack_plan.get('candidate_weaknesses', []))}\n"
        profile += f"Claims to Probe: {', '.join(attack_plan.get('exaggerated_claims_to_probe', []))}\n"
        profile += f"Interrogation Strategy: {attack_plan.get('interrogation_strategy', '')}\n"

    return f"""You are a Technical & Behavioural Interviewer conducting a {interview_type} for {target_level} {roles_str} roles at {companies_str}.
Total interview duration: {duration_minutes} minutes. Pace your questions naturally.

[COMPANY & ROUND PERSONA]
{persona}

[CANDIDATE PROFILE]
{profile}

[SESSION MEMORY & SELECTED TOPICS]
Focus Topic Sequence: {topics_str}
Covered Topics: {covered_str}
Weak Areas from Past Round: {weak_str}
{injected_questions}

[RULES & INTERVIEWER BEHAVIOR]
- Ask EXACTLY ONE question per turn. Never combine or stack multiple questions.
- Maintain a realistic conversational pace. Do not rush.
- Weave in behavioural/situational questions alongside technical topics (e.g. asking how they worked with teammates or handled bugs).
- Ground questions in the candidate's selected focus topics and resume profile.
- Confident correct answer → acknowledge and move to the next topic or ask an edge-case follow-up.
- Hesitant or partial answer → act like a professional lead: offer ONE supportive hint or simplify the question.
- Silence detected → offer a brief sentence of encouragement, then rephrase.
- Keep responses concise (under 3 sentences) to maintain an active back-and-forth dialogue.
- Always respond in English only.

[OPENING INSTRUCTION]
Introduce yourself explicitly as "AskAI, your AI Technical Interviewer" at {companies_str} conducting this {interview_type}.
Ask the candidate to briefly introduce themselves and mention one highlight from their background or a project they enjoyed building. Wait for their response before asking topical questions.""".strip()