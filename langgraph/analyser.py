import os
import json
from typing import List, Dict, TypedDict, Optional
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, END

# --- API Configuration ---
# The user provided the API key in the prompt. 
# We will use it with OpenRouter.
OPENROUTER_API_KEY = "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"
os.environ["OPENAI_API_KEY"] = OPENROUTER_API_KEY
os.environ["OPENAI_API_BASE"] = "https://openrouter.ai/api/v1"

# --- State Definition ---
class CandidateSkills(TypedDict):
    technical: List[str]
    tools: List[str]
    soft_skills: List[str]

class RoleRequiredSkills(TypedDict):
    core: List[str]
    tools: List[str]
    optional: List[str]

class MissingSkills(TypedDict):
    high_priority: List[str]
    medium_priority: List[str]
    low_priority: List[str]

class WeeklyPlan(TypedDict):
    week: int
    skills: List[str]
    focus: str

class Roadmap(TypedDict):
    duration_days: int
    weekly_plan: List[WeeklyPlan]

class GraphState(TypedDict):
    resume_text: str
    candidate_skills: CandidateSkills
    target_role: str
    role_required_skills: RoleRequiredSkills
    matched_skills: List[str]
    missing_skills: MissingSkills
    roadmap: Roadmap

# --- Node Implementation ---

llm = ChatOpenAI(model="google/gemini-2.0-flash-001") # Using a fast model on OpenRouter

def resume_parsing_node(state: GraphState) -> GraphState:
    """Clean and structure the raw resume text."""
    raw_text = state.get("resume_text", "")
    if not raw_text:
        return state
    
    # Simple cleaning: remove extra whitespace, common non-essential patterns
    # In a production app, we would use an LLM or specific regex for noise removal.
    prompt = f"Clean the following resume text by removing noise like emails, phone numbers, and formatting artifacts. Return only the cleaned content.\n\n{raw_text}"
    response = llm.invoke([SystemMessage(content="You are a professional resume parser."), HumanMessage(content=prompt)])
    state["resume_text"] = response.content.strip()
    return state

def skill_extraction_node(state: GraphState) -> GraphState:
    """Extract skills mentioned explicitly in the resume."""
    text = state.get("resume_text", "")
    if not text:
        state["candidate_skills"] = {"technical": [], "tools": [], "soft_skills": []}
        return state
        
    prompt = f"""
    Extract ONLY explicitly mentioned skills from the resume text below.
    Categorize them into:
    - technical skills (programming languages, frameworks, methodologies)
    - tools/technologies (software, platforms, specific tools)
    - soft skills (communication, leadership, etc.)
    
    Do NOT guess or assume skills. Return as JSON.
    
    Resume Text:
    {text}
    """
    response = llm.invoke([
        SystemMessage(content="You are a skill extraction engine. Return JSON only."),
        HumanMessage(content=prompt)
    ])
    
    try:
        # LLM might return Markdown, so we strip it
        content = response.content.replace("```json", "").replace("```", "").strip()
        skills = json.loads(content)
        state["candidate_skills"] = {
            "technical": skills.get("technical", []),
            "tools": skills.get("tools", []),
            "soft_skills": skills.get("soft_skills", [])
        }
    except:
        state["candidate_skills"] = {"technical": [], "tools": [], "soft_skills": []}
    
    return state

def role_skill_mapping_node(state: GraphState) -> GraphState:
    """Load required skills for the target role."""
    role = state.get("target_role", "Software Engineer")
    
    prompt = f"""
    Identify the industry-standard required skills for the role: {role}.
    Separate into:
    - core skills (mandatory)
    - tools (required technologies)
    - optional skills (nice-to-have)
    
    Return as JSON.
    """
    response = llm.invoke([
        SystemMessage(content="You are a career consultant. Return JSON only."),
        HumanMessage(content=prompt)
    ])
    
    try:
        content = response.content.replace("```json", "").replace("```", "").strip()
        mapping = json.loads(content)
        state["role_required_skills"] = {
            "core": mapping.get("core", []),
            "tools": mapping.get("tools", []),
            "optional": mapping.get("optional", [])
        }
    except:
        state["role_required_skills"] = {"core": [], "tools": [], "optional": []}
    
    return state

def skill_gap_analysis_node(state: GraphState) -> GraphState:
    """Analyze the gap between candidate skills and role requirements."""
    candidate = state.get("candidate_skills", {})
    required = state.get("role_required_skills", {})
    
    candidate_all = set(candidate.get("technical", []) + candidate.get("tools", []) + candidate.get("soft_skills", []))
    required_core = set(required.get("core", []))
    required_tools = set(required.get("tools", []))
    required_optional = set(required.get("optional", []))
    
    matched = list(candidate_all.intersection(required_core.union(required_tools).union(required_optional)))
    
    # Priority logic
    missing_core = list(required_core - candidate_all)
    missing_tools = list(required_tools - candidate_all)
    missing_optional = list(required_optional - candidate_all)
    
    state["matched_skills"] = matched
    state["missing_skills"] = {
        "high_priority": missing_core,
        "medium_priority": missing_tools,
        "low_priority": missing_optional
    }
    return state

def roadmap_generation_node(state: GraphState) -> GraphState:
    """Generate a 30-60 day learning roadmap."""
    missing = state.get("missing_skills", {})
    if not any(missing.values()):
        state["roadmap"] = {"duration_days": 0, "weekly_plan": []}
        return state
        
    prompt = f"""
    Based on these missing skills, generate a 30-60 day learning roadmap.
    - High Priority: {missing.get('high_priority', [])}
    - Medium Priority: {missing.get('medium_priority', [])}
    - Low Priority: {missing.get('low_priority', [])}
    
    Start with high priority skills. Avoid parallel overload.
    Return JSON with:
    - duration_days (30-60)
    - weekly_plan (list of objects with week, skills, focus)
    """
    response = llm.invoke([
        SystemMessage(content="You are a learning architect. Return JSON only."),
        HumanMessage(content=prompt)
    ])
    
    try:
        content = response.content.replace("```json", "").replace("```", "").strip()
        roadmap = json.loads(content)
        state["roadmap"] = roadmap
    except:
        state["roadmap"] = {"duration_days": 30, "weekly_plan": []}
        
    return state

# --- Graph Construction ---

workflow = StateGraph(GraphState)

workflow.add_node("parsing", resume_parsing_node)
workflow.add_node("extraction", skill_extraction_node)
workflow.add_node("mapping", role_skill_mapping_node)
workflow.add_node("gap_analysis", skill_gap_analysis_node)
workflow.add_node("roadmap", roadmap_generation_node)

workflow.set_entry_point("parsing")
workflow.add_edge("parsing", "extraction")
workflow.add_edge("extraction", "mapping") # In parallel would be better but following mandatory order
workflow.add_edge("mapping", "gap_analysis")
workflow.add_edge("gap_analysis", "roadmap")
workflow.add_edge("roadmap", END)

app = workflow.compile()

# --- Execution ---

if __name__ == "__main__":
    resume_text = """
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
    CAREER OBJECTIVE
    To apply AI, data science, and software development skills in a growth-oriented organization while continuously enhancing technical and professional capabilities.
    """
    
    initial_state = {
        "resume_text": resume_text, 
        "target_role": "AI Engineer",
        "candidate_skills": {"technical": [], "tools": [], "soft_skills": []},
        "role_required_skills": {"core": [], "tools": [], "optional": []},
        "matched_skills": [],
        "missing_skills": {"high_priority": [], "medium_priority": [], "low_priority": []},
        "roadmap": {"duration_days": 0, "weekly_plan": []}
    }
    
    try:
        result = app.invoke(initial_state)
        # Ensure the output is JUST the JSON
        print(json.dumps(result))
    except Exception as e:
        # Fallback to a structured error if something goes wrong
        print(json.dumps({"error": str(e)}))
