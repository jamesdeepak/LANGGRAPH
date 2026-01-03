import os
import json
import requests
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Optional
import pypdf
import io

import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="SKILLQUEST AI")

# Allow CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- LLM Logic (from final_analyser.py) ---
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
    try:
        response = requests.post(url, headers=headers, data=json.dumps(payload), timeout=45)
        response.raise_for_status()
        res_json = response.json()
        if 'choices' not in res_json:
            logger.error(f"OpenRouter Error: {res_json}")
            return {}
        content = res_json['choices'][0]['message']['content']
        return json.loads(content)
    except Exception as e:
        logger.error(f"LLM Error: {str(e)}")
        return {}

# --- Nodes ---

def node_1_parsing(resume_text):
    prompt = f"Clean the following resume text by removing noise (emails, phone numbers, formatting artifacts). Do NOT infer skills.\n\nText:\n{resume_text}"
    schema = '{"cleaned_text": "string"}'
    result = call_llm(prompt, "You are a professional resume parser.", schema)
    return result.get("cleaned_text", resume_text)

def node_2_extraction(cleaned_text):
    prompt = f"Extract ONLY explicitly mentioned skills from the resume text. Do NOT guess or assume skills.\n\nText:\n{cleaned_text}"
    schema = '{"technical": ["string"], "tools": ["string"], "soft_skills": ["string"]}'
    result = call_llm(prompt, "You are a skill extractor.", schema)
    return {
        "technical": result.get("technical", []),
        "tools": result.get("tools", []),
        "soft_skills": result.get("soft_skills", [])
    }

def node_3_mapping(target_role):
    prompt = f"Identify industry-standard required skills for the role: {target_role}. Separate into core, tools, and optional."
    schema = '{"core": ["string"], "tools": ["string"], "optional": ["string"]}'
    result = call_llm(prompt, "You are an industry expert.", schema)
    return {
        "core": result.get("core", []),
        "tools": result.get("tools", []),
        "optional": result.get("optional", [])
    }

def node_4_gap_analysis(cand, req):
    prompt = f"Compare candidate skills: {cand} with required skills: {req}. Match them and find missing ones. High priority = core skills missing. Medium = tools missing. Low = optional missing."
    schema = '{"matched_skills": ["string"], "missing_skills": {"high_priority": ["string"], "medium_priority": ["string"], "low_priority": ["string"]}}'
    result = call_llm(prompt, "You are a recruitment specialist.", schema)
    return result

def node_5_roadmap(missing):
    prompt = f"Generate a 30-60 day learning roadmap for these missing skills: {missing}. Progress logically starting with high priority. Duration must be 30-60 days."
    schema = '{"duration_days": number, "weekly_plan": [{"week": number, "skills": ["string"], "focus": "string"}]}'
    result = call_llm(prompt, "You are a career coach.", schema)
    return result

# --- API Endpoints ---

class AnalysisRequest(BaseModel):
    resume_text: str
    target_role: str

@app.post("/analyze")
async def analyze_resume(
    target_role: str = Form(...),
    resume_text: Optional[str] = Form(None),
    resume_file: Optional[UploadFile] = File(None)
):
    logger.info(f"Analyzing resume quest for role: {target_role}")
    
    text_content = resume_text
    
    if resume_file:
        try:
            content = await resume_file.read()
            pdf_reader = pypdf.PdfReader(io.BytesIO(content))
            text_content = ""
            for page in pdf_reader.pages:
                text_content += page.extract_text()
            logger.info("PDF extraction successful.")
        except Exception as e:
            logger.error(f"PDF Error: {e}")
            raise HTTPException(status_code=400, detail="Failed to parse PDF")
            
    if not text_content or len(text_content.strip()) < 10:
        raise HTTPException(status_code=400, detail="No enough resume text content provided")

    try:
        # Step 1: Parsing
        cleaned_text = node_1_parsing(text_content)
        if not cleaned_text: cleaned_text = text_content
        
        # Step 2: Extraction
        candidate_skills = node_2_extraction(cleaned_text)
        
        # Step 3: Mapping
        role_required_skills = node_3_mapping(target_role)
        
        # Step 4: Gap Analysis
        gap_results = node_4_gap_analysis(candidate_skills, role_required_skills)
        
        # Step 5: Roadmap
        roadmap = node_5_roadmap(gap_results.get("missing_skills", {}))
        
        final_state = {
            "resume_text": cleaned_text,
            "candidate_skills": candidate_skills,
            "target_role": target_role,
            "role_required_skills": role_required_skills,
            "matched_skills": gap_results.get("matched_skills", []),
            "missing_skills": gap_results.get("missing_skills", {"high_priority": [], "medium_priority": [], "low_priority": []}),
            "roadmap": roadmap
        }
        logger.info("Quest Generation complete.")
        return final_state
    except Exception as e:
        logger.error(f"Quest failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# Mount static files
if os.path.exists("static"):
    app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
