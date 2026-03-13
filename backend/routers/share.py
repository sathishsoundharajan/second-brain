from fastapi import APIRouter, HTTPException, Query
from typing import Optional
import secrets
from datetime import datetime, timedelta
from database import get_db
from pydantic import BaseModel

router = APIRouter(prefix="/api/share", tags=["Sharing"])

class ShareCreate(BaseModel):
    article_id: Optional[int] = None
    cluster_id: Optional[int] = None
    expiry_days: int = 7

@router.post("")
async def create_share(data: ShareCreate):
    token = secrets.token_urlsafe(16)
    expires_at = datetime.now() + timedelta(days=data.expiry_days)
    
    with get_db() as conn:
        conn.execute(
            """INSERT INTO shares (token, article_id, cluster_id, expires_at) 
               VALUES (?, ?, ?, ?)""",
            (token, data.article_id, data.cluster_id, expires_at.isoformat())
        )
    
    return {"token": token, "url": f"/public/view/{token}", "expires_at": expires_at}

@router.get("/view/{token}")
async def get_shared_content(token: str):
    with get_db() as conn:
        share = conn.execute(
            "SELECT * FROM shares WHERE token = ?", (token,)
        ).fetchone()
        
        if not share:
            raise HTTPException(status_code=404, detail="Share link not found")
        
        # Check expiry
        if share['expires_at']:
            expiry = datetime.fromisoformat(share['expires_at'])
            if expiry < datetime.now():
                raise HTTPException(status_code=410, detail="Share link has expired")
        
        # Fetch content
        if share['article_id']:
            article = conn.execute(
                "SELECT * FROM articles WHERE id = ?", (share['article_id'],)
            ).fetchone()
            return {"type": "article", "data": dict(article) if article else None}
            
        elif share['cluster_id'] is not None:
            # For clusters, return subset of articles in that cluster
            articles = conn.execute(
                """SELECT id, title, summary, thematic_label, cluster_id 
                   FROM articles 
                   WHERE cluster_id = ? 
                   LIMIT 50""",
                (share['cluster_id'],)
            ).fetchall()
            
            label = ""
            if articles:
                label = articles[0]['thematic_label']
            
            return {
                "type": "cluster", 
                "label": label,
                "articles": [dict(a) for a in articles]
            }
            
    raise HTTPException(status_code=400, detail="Invalid share data")
