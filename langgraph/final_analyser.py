import os
import json
import requests

# --- API Configuration ---
OPENROUTER_API_KEY = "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"

def call_llm(prompt, system_prompt, schema_hint):
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }
    full_prompt = f"{prompt}\n\nSTRICT JSON SCHEMA: {schema_hint}\nReturn ONLY the JSON object."
    payload = {
        "model": "google/gemini-2.0-flash-001",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": full_prompt}
        ],
        "response_format": {"type": "json_object"}
    }
    response = requests.post(url, headers=headers, data=json.dumps(payload))
    res_json = response.json()
    try:
        content = res_json['choices'][0]['message']['content']
        return json.loads(content)
    except Exception as e:
        # If API fails or JSON is invalid, return empty structure based on hint
        return {}

# --- State ---
state = {
    "resume_text": "",
    "candidate_skills": {"technical": [], "tools": [], "soft_skills": []},
    "target_role": "AI Engineer",
    "role_required_skills": {"core": [], "tools": [], "optional": []},
    "matched_skills": [],
    "missing_skills": {"high_priority": [], "medium_priority": [], "low_priority": []},
    "roadmap": {"duration_days": 0, "weekly_plan": []}
}

# --- Nodes ---

def node_1_parsing(state):
    prompt = f"Clean the following resume text by removing noise (emails, phone numbers, formatting artifacts). Do NOT infer skills.\n\nText:\n{state['resume_text']}"
    schema = '{"cleaned_text": "string"}'
    result = call_llm(prompt, "You are a professional resume parser.", schema)
    state["resume_text"] = result.get("cleaned_text", state["resume_text"])
    return state

def node_2_extraction(state):
    prompt = f"Extract ONLY explicitly mentioned skills from the resume text. Do NOT guess or assume skills.\n\nText:\n{state['resume_text']}"
    schema = '{"technical": ["string"], "tools": ["string"], "soft_skills": ["string"]}'
    result = call_llm(prompt, "You are a skill extractor.", schema)
    state["candidate_skills"] = {
        "technical": result.get("technical", []),
        "tools": result.get("tools", []),
        "soft_skills": result.get("soft_skills", [])
    }
    return state

def node_3_mapping(state):
    prompt = f"Identify industry-standard required skills for the role: {state['target_role']}. Separate into core, tools, and optional."
    schema = '{"core": ["string"], "tools": ["string"], "optional": ["string"]}'
    result = call_llm(prompt, "You are an industry expert.", schema)
    state["role_required_skills"] = {
        "core": result.get("core", []),
        "tools": result.get("tools", []),
        "optional": result.get("optional", [])
    }
    return state

def node_4_gap_analysis(state):
    prompt = f"Compare candidate skills: {state['candidate_skills']} with required skills: {state['role_required_skills']}. Match them and find missing ones. High priority = core skills missing. Medium = tools missing. Low = optional missing."
    schema = '{"matched_skills": ["string"], "missing_skills": {"high_priority": ["string"], "medium_priority": ["string"], "low_priority": ["string"]}}'
    result = call_llm(prompt, "You are a recruitment specialist.", schema)
    state["matched_skills"] = result.get("matched_skills", [])
    state["missing_skills"] = result.get("missing_skills", {
        "high_priority": [], "medium_priority": [], "low_priority": []
    })
    return state

def node_5_roadmap(state):
    prompt = f"Generate a 30-60 day learning roadmap for these missing skills: {state['missing_skills']}. Progress logically starting with high priority. Duration must be 30-60 days."
    schema = '{"duration_days": number, "weekly_plan": [{"week": number, "skills": ["string"], "focus": "string"}]}'
    result = call_llm(prompt, "You are a career coach.", schema)
    state["roadmap"] = {
        "duration_days": result.get("duration_days", 30),
        "weekly_plan": result.get("weekly_plan", [])
    }
    return state

# --- Main Execution ---
if __name__ == "__main__":
    # Sanjay's Resume Text (Extracted earlier)
    state["resume_text"] = """
    SANJAY KUMAR B
    Artificial Intelligence & Data Science Student
    SUMMARY
    Future-focused student specializing in AI, data science, and full-stack development. Passionate about building scalable, data-driven solutions and contributing to high-impact technology teams.
    TECHNICAL SKILLS
    Python, JavaScript, SQL | HTML, CSS, Flask, React (basic) | NumPy, Pandas, Matplotlib, Scikit-learn | MySQL, SQLite | Git, GitHub, VS Code 
    PROJECTS
    RAG-Based Web Application – Built a document-based intelligent query system using Retrieval-Augmented Generation for improved contextual responses.
    Data Analytics Projects – Performed EDA, visualization, and insight extraction from structured datasets.
    Full-Stack Mini Projects – Developed responsive applications with backend integration and CRUD operations.
    EDUCATION
    B.Tech – Artificial Intelligence & Data Science
    Annai Mira College of Engineering and Technology (Anna University)
    """
    state["target_role"] = "AI Engineer"

    # Execute workflow sequentially (simulating LangGraph)
    state = node_1_parsing(state)
    state = node_2_extraction(state)
    state = node_3_mapping(state)
    state = node_4_gap_analysis(state)
    state = node_5_roadmap(state)

    # FINAL OUTPUT: Strictly JSON, no extra text
    print(json.dumps(state))
