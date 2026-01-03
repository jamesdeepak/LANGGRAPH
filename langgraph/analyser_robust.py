import os
import json
import requests
from typing import List, Dict, TypedDict

# --- API Configuration ---
OPENROUTER_API_KEY = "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"

def call_llm(prompt, system_prompt="You are a helpful assistant."):
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "google/gemini-2.0-flash-001",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ],
        "response_format": {"type": "json_object"}
    }
    response = requests.post(url, headers=headers, data=json.dumps(payload))
    res_json = response.json()
    if 'choices' in res_json:
        return json.loads(res_json['choices'][0]['message']['content'])
    else:
        raise Exception(f"API Error: {res_json}")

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
    # Cleaning the text
    text = state["resume_text"]
    prompt = f"Clean this resume text. Remove formatting noise, emails, and phone numbers. Return JSON with 'cleaned_text' field.\n\n{text}"
    result = call_llm(prompt, "You are a resume cleaner. Output JSON.")
    state["resume_text"] = result["cleaned_text"]
    return state

def node_2_extraction(state):
    text = state["resume_text"]
    prompt = f"Extract skills from this resume. Categorize into 'technical', 'tools', and 'soft_skills'. Return JSON.\n\n{text}"
    result = call_llm(prompt, "You are a skill extractor. Output JSON only.")
    state["candidate_skills"] = {
        "technical": result.get("technical", []),
        "tools": result.get("tools", []),
        "soft_skills": result.get("soft_skills", [])
    }
    return state

def node_3_mapping(state):
    role = state["target_role"]
    prompt = f"What are the required skills for a '{role}'? Categorize into 'core', 'tools', and 'optional'. Return JSON."
    result = call_llm(prompt, "You are a career expert. Output JSON.")
    state["role_required_skills"] = {
        "core": result.get("core", []),
        "tools": result.get("tools", []),
        "optional": result.get("optional", [])
    }
    return state

def node_4_gap_analysis(state):
    cand = state["candidate_skills"]
    req = state["role_required_skills"]
    
    # Simple matching logic + LLM for priority
    prompt = f"Compare candidate skills {cand} with required skills {req}. Identify 'matched_skills' and 'missing_skills' (high_priority, medium_priority, low_priority). Return JSON."
    result = call_llm(prompt, "You are a gap analyst. Output JSON.")
    state["matched_skills"] = result.get("matched_skills", [])
    state["missing_skills"] = result.get("missing_skills", {
        "high_priority": [], "medium_priority": [], "low_priority": []
    })
    return state

def node_5_roadmap(state):
    missing = state["missing_skills"]
    prompt = f"Create a 30-60 day roadmap for these missing skills: {missing}. Return JSON with 'duration_days' and 'weekly_plan' (list of {{week, skills, focus}})."
    result = call_llm(prompt, "You are a learning architect. Output JSON.")
    state["roadmap"] = {
        "duration_days": result.get("duration_days", 30),
        "weekly_plan": result.get("weekly_plan", [])
    }
    return state

# --- Execution ---
if __name__ == "__main__":
    raw_resume = """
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
    state["resume_text"] = raw_resume
    
    state = node_1_parsing(state)
    state = node_2_extraction(state)
    state = node_3_mapping(state)
    state = node_4_gap_analysis(state)
    state = node_5_roadmap(state)
    
    print(json.dumps(state))
