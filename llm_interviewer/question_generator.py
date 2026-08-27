def decide_categories(
    resume_parsed: dict = None,
    target_level: str = "Mid-Level",
    preferred_companies: list = None,
    interview_type: str = "Technical Round",
    selected_topics: list = None
) -> list[str]:
    if preferred_companies is None:
        preferred_companies = []
    if selected_topics is None:
        selected_topics = []
    if resume_parsed is None:
        resume_parsed = {}

    # If user explicitly selected topics, prioritize those exact topics first
    if selected_topics:
        # Standardize topic names
        topic_map = {
            "oops": "oops",
            "dbms": "dbms_sql",
            "sql": "dbms_sql",
            "dbms & sql": "dbms_sql",
            "os": "os",
            "operating systems": "os",
            "cn": "cn",
            "computer networks": "cn",
            "cloud": "cloud",
            "cloud & devops": "cloud",
            "dsa": "dsa",
            "data structures & algorithms": "dsa",
            "system design": "system_design",
            "behavioural": "behavioural",
            "hr / behavioural": "behavioural",
            "aptitude": "aptitude",
            "puzzles & aptitude": "aptitude"
        }
        normalized = []
        for t in selected_topics:
            k = topic_map.get(t.lower().strip(), t.lower().strip())
            if k not in normalized:
                normalized.append(k)
        
        # Add behavioural if interview type includes it
        if "hr" in interview_type.lower() or "behavioural" in interview_type.lower():
            if "behavioural" not in normalized:
                normalized.insert(0, "behavioural")

        return normalized

    # Default category scoring based on round type
    categories = {
        "dsa"                : 0.0,
        "oops"               : 0.0,
        "dbms_sql"           : 0.0,
        "os"                 : 0.0,
        "cn"                 : 0.0,
        "cloud"              : 0.0,
        "projects"           : 0.0,
        "system_design"      : 0.0,
        "behavioural"        : 0.0,
        "aptitude"           : 0.0,
    }

    round_type_lower = interview_type.lower()

    if "hr" in round_type_lower or "behavioural" in round_type_lower:
        categories["behavioural"] = 5.0
        categories["projects"]    = 4.0
        categories["oops"]        = 1.0
    elif "apti" in round_type_lower or "logical" in round_type_lower:
        categories["aptitude"]    = 5.0
        categories["dsa"]         = 3.0
        categories["behavioural"] = 2.0
    else: # Technical or Comprehensive
        categories["dsa"]         = 3.5
        categories["oops"]        = 3.0
        categories["dbms_sql"]    = 3.0
        categories["os"]          = 2.5
        categories["cn"]          = 2.5
        categories["projects"]    = 2.5
        categories["behavioural"] = 2.0  # Keep behavioural woven in!

        level_lower = target_level.lower() if target_level else ""
        if "easy" in level_lower:
            categories["system_design"] = 0.0
            categories["behavioural"] += 1.5
            categories["oops"] += 1.0
        elif "hard" in level_lower or "senior" in level_lower:
            categories["system_design"] = 3.5
            categories["cloud"] = 2.5

    # Sort by weight descending, drop zeros, return ordered list
    return [
        topic for topic, weight in
        sorted(categories.items(), key=lambda x: x[1], reverse=True)
        if weight > 0
    ]