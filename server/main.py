from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Form, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
import json
import asyncio
import os
import sys

# Ensure parent directory is in path to import existing modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from resume_parser.resume_parser import parse_resume
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="AskAI API")

# Mount static files for the frontend
client_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "client")
app.mount("/static", StaticFiles(directory=os.path.join(client_dir, "static")), name="static")

@app.get("/", response_class=HTMLResponse)
async def get_index():
    with open(os.path.join(client_dir, "index.html"), "r", encoding="utf-8") as f:
        return f.read()

@app.get("/health")
async def health_check():
    return {"status": "ok"}

from pydantic import BaseModel
from sqlalchemy.orm import Session
from fastapi import Depends
import jwt
from server.database import get_db, User, InterviewSession

SECRET_KEY = os.environ.get("JWT_SECRET", "super_secret_askai_key")

class UserLogin(BaseModel):
    username: str
    password: str

class UserRegister(BaseModel):
    username: str
    password: str
    email: str
    full_name: str

@app.post("/api/register")
async def register(user: UserRegister, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.username == user.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already registered")
    
    existing_email = db.query(User).filter(User.email == user.email).first()
    if existing_email:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    new_user = User(username=user.username, email=user.email, full_name=user.full_name)
    new_user.set_password(user.password)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    token = jwt.encode({"user_id": new_user.id, "username": new_user.username}, SECRET_KEY, algorithm="HS256")
    return {"token": token, "username": new_user.username}

@app.post("/api/login")
async def login(user: UserLogin, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.username == user.username).first()
    if not db_user or not db_user.check_password(user.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    
    token = jwt.encode({"user_id": db_user.id, "username": db_user.username}, SECRET_KEY, algorithm="HS256")
    return {"token": token, "username": db_user.username}

@app.get("/api/history")
async def get_history(token: str, db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        user_id = payload.get("user_id")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
        
    db_user = db.query(User).filter(User.id == user_id).first()
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found")

    sessions = db.query(InterviewSession).filter(InterviewSession.user_id == user_id).order_by(InterviewSession.created_at.desc()).all()
    
    session_list = []
    all_weaknesses = []
    latest_summary = "No completed interviews yet. Start an interview session to generate your AI performance evaluation and growth roadmap."
    latest_recommendation = ""

    for i, s in enumerate(sessions):
        rep = {}
        if s.report_json:
            try:
                rep = json.loads(s.report_json)
            except Exception:
                rep = {}
        
        if i == 0 and rep.get("summary"):
            latest_summary = rep.get("summary")
            latest_recommendation = rep.get("key_recommendation", "")

        if rep.get("weaknesses"):
            for w in rep.get("weaknesses"):
                if w and w not in all_weaknesses:
                    all_weaknesses.append(w)

        session_list.append({
            "id": s.id,
            "company": s.target_company or "General Tech",
            "role": s.target_role or "Software Engineer",
            "level": s.difficulty_level or "Mid-Level",
            "score": s.overall_score or 0,
            "verdict": s.verdict or "Completed",
            "date": s.created_at.strftime("%Y-%m-%d %H:%M"),
            "summary": rep.get("summary", ""),
            "strengths": rep.get("strengths", []),
            "weaknesses": rep.get("weaknesses", []),
            "recommendation": rep.get("key_recommendation", ""),
            "topic_scores": rep.get("topic_scores", {})
        })

    avg_score = round(sum(s.get("score", 0) for s in session_list) / len(session_list), 1) if session_list else 0

    return {
        "user": {
            "username": db_user.username,
            "full_name": db_user.full_name or db_user.username,
            "email": db_user.email
        },
        "stats": {
            "total_interviews": len(session_list),
            "average_score": avg_score,
            "latest_summary": latest_summary,
            "latest_recommendation": latest_recommendation,
            "areas_to_improve": all_weaknesses[:5] if all_weaknesses else ["Complete your first full interview to discover targeted areas for improvement."]
        },
        "sessions": session_list
    }

@app.post("/api/setup")
async def setup_interview(
    resume: UploadFile = File(None),
    companies: str = Form(""),
    roles: str = Form(""),
    level: str = Form("Mid-Level"),
    duration: int = Form(20),
    focus_weak: bool = Form(True),
    llm_backend: str = Form("Local (Ollama)"),
    interview_type: str = Form("Technical Round"),
    topics: str = Form(""),
    token: str = Form("")
):
    """
    Parses the resume and returns the initial interview configuration.
    """
    resume_parsed = {}
    # Save temp file
    temp_path = f"temp_{resume.filename}" if resume else None
    if temp_path:
        with open(temp_path, "wb") as f:
            f.write(await resume.read())
            
    try:
        api_key = os.environ.get("GROQ_API_KEY", "")
        if temp_path:
            resume_parsed, _ = parse_resume(temp_path, llm_backend=llm_backend, api_key=api_key)
        else:
            resume_parsed = {}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse resume: {e}")
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)

    company_list = [c.strip() for c in companies.split(",") if c.strip()]
    role_list = [r.strip() for r in roles.split(",") if r.strip()]
    topic_list = [t.strip() for t in topics.split(",") if t.strip()]

    return {
        "status": "success",
        "config": {
            "resume_parsed": resume_parsed,
            "companies": company_list,
            "roles": role_list,
            "level": level,
            "duration": duration,
            "focus_weak": focus_weak,
            "llm_backend": llm_backend,
            "interview_type": interview_type,
            "topics": topic_list,
            "token": token
        }
    }

@app.websocket("/api/interview")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    print("[WS] Client connected")
    
    from server.pipeline_async import handle_interview_session
    
    try:
        # Wait for the initial config message from the client
        config_msg = await websocket.receive_text()
        config = json.loads(config_msg)
        
        await handle_interview_session(websocket, config)
        
    except WebSocketDisconnect:
        print("[WS] Client disconnected")
    except Exception as e:
        print(f"[WS] Error: {e}")
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except:
            pass
    finally:
        try:
            await websocket.close()
        except:
            pass

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("server.main:app", host="0.0.0.0", port=port, reload=True)


