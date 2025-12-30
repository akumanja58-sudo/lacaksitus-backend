import os
import sqlite3
from typing import List, Dict, Any
from contextlib import contextmanager

from fastapi import FastAPI, Query, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

app = FastAPI(title="Lacaksitus API")

# CORS Middleware - Fixed
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# Handle preflight OPTIONS request manually
@app.options("/{rest_of_path:path}")
async def preflight_handler(request: Request, rest_of_path: str):
    return JSONResponse(
        content=None,
        headers={
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
            "Access-Control-Allow-Headers": "*",
        },
    )

# Database setup
DB_FILE = "search_engine.db"

@contextmanager
def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()

def init_db():
    """Initialize database with keywords table"""
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS keywords (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                keyword TEXT NOT NULL UNIQUE,
                target_url TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Insert sample data if empty
        cursor = conn.execute("SELECT COUNT(*) FROM keywords")
        count = cursor.fetchone()[0]
        
        if count == 0:
            sample_data = [
                ('tokopedia', 'https://tokopedia.com'),
                ('shopee', 'https://shopee.co.id'),
                ('github', 'https://github.com'),
                ('google', 'https://google.com'),
                ('youtube', 'https://youtube.com'),
                ('instagram', 'https://instagram.com'),
                ('facebook', 'https://facebook.com'),
                ('twitter', 'https://twitter.com'),
            ]
            conn.executemany(
                "INSERT INTO keywords (keyword, target_url) VALUES (?, ?)",
                sample_data
            )
        conn.commit()

# Initialize database on startup
init_db()

# Pydantic models
class KeywordCreate(BaseModel):
    keyword: str
    target_url: str

class AdminLogin(BaseModel):
    password: str

# Admin password (ganti sesuai keinginan)
ADMIN_PASSWORD = "admin123"

# -------------------------------
# Public Endpoints
# -------------------------------

@app.get("/")
def read_root():
    return {"message": "Lacaksitus API - Keyword Redirect System"}

@app.get("/search")
def search(q: str = Query(..., min_length=1)) -> Dict[str, Any]:
    """
    Cek keyword di database.
    Kalau ada → return URL untuk redirect
    Kalau gak ada → return error
    """
    keyword = q.strip().lower()
    
    with get_db() as conn:
        cursor = conn.execute(
            "SELECT target_url FROM keywords WHERE LOWER(keyword) = ?",
            (keyword,)
        )
        result = cursor.fetchone()
    
    if result:
        return {
            "found": True,
            "keyword": q,
            "redirect_url": result["target_url"]
        }
    else:
        return {
            "found": False,
            "keyword": q,
            "message": f"Keyword '{q}' tidak ditemukan"
        }

@app.get("/trending")
def trending() -> Dict[str, Any]:
    """Return list of available keywords as trending"""
    with get_db() as conn:
        cursor = conn.execute("SELECT keyword FROM keywords ORDER BY RANDOM() LIMIT 8")
        keywords = [row["keyword"] for row in cursor.fetchall()]
    
    return {"trending": keywords}

# -------------------------------
# Admin Endpoints
# -------------------------------

@app.post("/admin/login")
def admin_login(data: AdminLogin) -> Dict[str, Any]:
    """Verify admin password"""
    if data.password == ADMIN_PASSWORD:
        return {"success": True, "message": "Login berhasil"}
    else:
        raise HTTPException(status_code=401, detail="Password salah")

@app.get("/admin/keywords")
def get_keywords() -> Dict[str, Any]:
    """Get all keywords"""
    with get_db() as conn:
        cursor = conn.execute("SELECT * FROM keywords ORDER BY keyword")
        keywords = [dict(row) for row in cursor.fetchall()]
    
    return {"keywords": keywords, "total": len(keywords)}

@app.post("/admin/keywords")
def add_keyword(data: KeywordCreate) -> Dict[str, Any]:
    """Add new keyword"""
    keyword = data.keyword.strip().lower()
    target_url = data.target_url.strip()
    
    if not keyword or not target_url:
        raise HTTPException(status_code=400, detail="Keyword dan URL harus diisi")
    
    with get_db() as conn:
        # Check if keyword exists
        cursor = conn.execute(
            "SELECT id FROM keywords WHERE LOWER(keyword) = ?",
            (keyword,)
        )
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="Keyword sudah ada")
        
        # Insert new keyword
        conn.execute(
            "INSERT INTO keywords (keyword, target_url) VALUES (?, ?)",
            (keyword, target_url)
        )
        conn.commit()
    
    return {"success": True, "message": "Keyword berhasil ditambahkan"}

@app.delete("/admin/keywords/{keyword_id}")
def delete_keyword(keyword_id: int) -> Dict[str, Any]:
    """Delete keyword by ID"""
    with get_db() as conn:
        cursor = conn.execute("SELECT id FROM keywords WHERE id = ?", (keyword_id,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Keyword tidak ditemukan")
        
        conn.execute("DELETE FROM keywords WHERE id = ?", (keyword_id,))
        conn.commit()
    
    return {"success": True, "message": "Keyword berhasil dihapus"}

@app.get("/admin/stats")
def get_stats() -> Dict[str, Any]:
    """Get admin statistics"""
    with get_db() as conn:
        cursor = conn.execute("SELECT COUNT(*) as total FROM keywords")
        total = cursor.fetchone()["total"]
    
    return {
        "total_keywords": total,
        "database": "SQLite",
        "status": "Active"
    }


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
