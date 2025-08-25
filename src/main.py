import os
import sqlite3
import time
from datetime import datetime
from typing import List, Dict, Any
from contextlib import contextmanager
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import requests
import structlog

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()

# Database configuration
DATABASE_PATH = "chat_history.db"

# Pydantic models
class ChatRequest(BaseModel):
    message: str

class ChatResponse(BaseModel):
    response: str
    tokens_used: int
    timestamp: str

class ChatHistoryItem(BaseModel):
    id: int
    prompt: str
    response: str
    tokens_used: int
    timestamp: str

class DatabaseManager:
    """Manages SQLite database operations for chat history."""
    
    def __init__(self, db_path: str = DATABASE_PATH):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize database with required tables."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS chat_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    prompt TEXT NOT NULL,
                    response TEXT NOT NULL,
                    tokens_used INTEGER NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Create index for faster timestamp queries
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_timestamp 
                ON chat_history(timestamp DESC)
            ''')
            
            conn.commit()
            
        logger.info("Database initialized", db_path=self.db_path)
    
    @contextmanager
    def get_connection(self):
        """Get database connection with automatic cleanup."""
        conn = sqlite3.connect(self.db_path)
        try:
            yield conn
        finally:
            conn.close()
    
    def save_chat_turn(self, prompt: str, response: str, tokens_used: int) -> int:
        """
        Save a chat turn to the database.
        
        Args:
            prompt: User's input message
            response: AI's response
            tokens_used: Number of tokens consumed
            
        Returns:
            ID of the inserted record
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO chat_history (prompt, response, tokens_used)
                VALUES (?, ?, ?)
            ''', (prompt, response, tokens_used))
            
            record_id = cursor.lastrowid
            conn.commit()
            
            logger.info(
                "Chat turn saved",
                record_id=record_id,
                prompt_length=len(prompt),
                response_length=len(response),
                tokens_used=tokens_used
            )
            
            return record_id
    
    def get_recent_history(self, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Get recent chat history.
        
        Args:
            limit: Maximum number of records to return
            
        Returns:
            List of chat history records
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, prompt, response, tokens_used, 
                       datetime(timestamp, 'localtime') as timestamp
                FROM chat_history 
                ORDER BY timestamp DESC 
                LIMIT ?
            ''', (limit,))
            
            columns = [description[0] for description in cursor.description]
            results = [dict(zip(columns, row)) for row in cursor.fetchall()]
            
            logger.info("Retrieved chat history", count=len(results))
            
            return results
    
    def get_stats(self) -> Dict[str, Any]:
        """Get database statistics."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Total records
            cursor.execute("SELECT COUNT(*) FROM chat_history")
            total_records = cursor.fetchone()[0]
            
            # Total tokens
            cursor.execute("SELECT SUM(tokens_used) FROM chat_history")
            total_tokens = cursor.fetchone()[0] or 0
            
            # Recent activity (last 24 hours)
            cursor.execute('''
                SELECT COUNT(*) FROM chat_history 
                WHERE timestamp > datetime('now', '-1 day')
            ''')
            recent_activity = cursor.fetchone()[0]
            
            return {
                "total_records": total_records,
                "total_tokens": total_tokens,
                "recent_activity_24h": recent_activity
            }

class ChatService:
    """Service for handling chat interactions with LLM."""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.mistral.ai/v1/chat/completions"
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json"
        }
        self.db = DatabaseManager()
    
    def estimate_tokens(self, text: str) -> int:
        """Rough token estimation (Claude uses ~4 chars per token)."""
        return len(text) // 4
    
    def chat(self, message: str) -> ChatResponse:
        """
        Process chat message and save to database.
        
        Args:
            message: User's input message
            
        Returns:
            ChatResponse with AI response and metadata
        """
        start_time = time.time()
        
        data = {
            "model": "mistral-tiny",
            "max_tokens": 500,
            "temperature": 0.7,
            "messages": [
                {
                    "role": "user",
                    "content": message
                }
            ]
        }
        
        try:
            response = requests.post(self.base_url, headers=self.headers, json=data, timeout=30)
            response.raise_for_status()
            
            result = response.json()
            ai_response = result["choices"][0]["message"]["content"].strip()
            
            # Estimate tokens used (input + output)
            tokens_used = self.estimate_tokens(message + ai_response)
            
            # Save to database
            timestamp = datetime.now().isoformat()
            record_id = self.db.save_chat_turn(message, ai_response, tokens_used)
            
            end_time = time.time()
            
            logger.info(
                "Chat processed successfully",
                record_id=record_id,
                response_time_ms=round((end_time - start_time) * 1000, 2),
                tokens_estimated=tokens_used
            )
            
            return ChatResponse(
                response=ai_response,
                tokens_used=tokens_used,
                timestamp=timestamp
            )
            
        except requests.exceptions.RequestException as e:
            logger.error("Chat request failed", error=str(e))
            raise HTTPException(status_code=500, detail=f"Chat service error: {str(e)}")
        except Exception as e:
            logger.error("Unexpected error in chat", error=str(e))
            raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")

# FastAPI application
app = FastAPI(
    title="Chat Database Logger",
    description="FastAPI service that logs chat interactions to SQLite",
    version="1.0.0"
)

# Global chat service instance
chat_service = None

@app.on_event("startup")
async def startup_event():
    """Initialize chat service on startup."""
    global chat_service
    load_dotenv()
    
    api_key = os.getenv("MISTRAL_API_KEY")
    if not api_key:
        logger.error("MISTRAL_API_KEY not found in environment variables")
        raise RuntimeError("Missing API key")
    
    chat_service = ChatService(api_key)
    logger.info("Chat service initialized")

@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    """
    Process chat message and return AI response.
    
    Args:
        request: Chat request with user message
        
    Returns:
        ChatResponse with AI response and metadata
    """
    if not chat_service:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    if not request.message or not request.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")
    
    logger.info("Processing chat request", message_length=len(request.message))
    
    try:
        response = chat_service.chat(request.message.strip())
        return response
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Unexpected error in chat endpoint", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")

@app.get("/history", response_model=List[ChatHistoryItem])
async def get_history(limit: int = 20):
    """
    Get recent chat history.
    
    Args:
        limit: Maximum number of records to return (default: 20, max: 100)
        
    Returns:
        List of recent chat history items
    """
    if not chat_service:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    # Validate and cap the limit
    if limit < 1:
        limit = 20
    elif limit > 100:
        limit = 100
    
    logger.info("Retrieving chat history", limit=limit)
    
    try:
        history = chat_service.db.get_recent_history(limit)
        
        # Convert to Pydantic models
        history_items = [
            ChatHistoryItem(
                id=item["id"],
                prompt=item["prompt"],
                response=item["response"],
                tokens_used=item["tokens_used"],
                timestamp=item["timestamp"]
            )
            for item in history
        ]
        
        return history_items
        
    except Exception as e:
        logger.error("Error retrieving history", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve history")

@app.get("/stats")
async def get_stats():
    """
    Get database statistics.
    
    Returns:
        Database usage statistics
    """
    if not chat_service:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    try:
        stats = chat_service.db.get_stats()
        logger.info("Retrieved database stats", stats=stats)
        return stats
    except Exception as e:
        logger.error("Error retrieving stats", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve statistics")

@app.get("/health")
async def health_check():
    """
    Health check endpoint.
    
    Returns:
        Service health status
    """
    try:
        # Test database connection
        if chat_service:
            stats = chat_service.db.get_stats()
            return {
                "status": "healthy",
                "database": "connected",
                "total_records": stats["total_records"],
                "timestamp": datetime.now().isoformat()
            }
        else:
            return {
                "status": "starting",
                "database": "not_initialized",
                "timestamp": datetime.now().isoformat()
            }
    except Exception as e:
        logger.error("Health check failed", error=str(e))
        return {
            "status": "unhealthy",
            "database": "error",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }

def main():
    """Main function for running the FastAPI server."""
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )

if __name__ == "__main__":
    main()
