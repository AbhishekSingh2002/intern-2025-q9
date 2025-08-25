# Q9: Database Logging with SQLite

FastAPI service that persists every chat interaction to an SQLite database with endpoints for chat and history retrieval.

## Features

- **SQLite Database**: Persistent storage for all chat interactions
- **FastAPI Endpoints**: RESTful API for chat and history
- **Automatic Logging**: Every chat turn saved with metadata
- **Token Tracking**: Estimated token usage per interaction
- **History Retrieval**: Get last 20 chat records
- **Database Stats**: Usage statistics and metrics
- **Health Checks**: Service health monitoring
- **CLI Interface**: Command-line chat with database logging

## Database Schema

```sql
CREATE TABLE chat_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prompt TEXT NOT NULL,
    response TEXT NOT NULL,
    tokens_used INTEGER NOT NULL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

## API Endpoints

### POST /chat
Send a message and get AI response (saved to database).

**Request:**
```json
{
    "message": "Hello, how are you?"
}
```

**Response:**
```json
{
    "response": "Hello! I'm doing well, thank you for asking...",
    "tokens_used": 45,
    "timestamp": "2024-01-01T10:30:00"
}
```

### GET /history?limit=20
Retrieve recent chat history (default: last 20 records).

**Response:**
```json
[
    {
        "id": 1,
        "prompt": "Hello, how are you?",
        "response": "Hello! I'm doing well...",
        "tokens_used": 45,
        "timestamp": "2024-01-01 10:30:00"
    }
]
```

### GET /stats
Get database usage statistics.

**Response:**
```json
{
    "total_records": 150,
    "total_tokens": 12450,
    "recent_activity_24h": 23
}
```

### GET /health
Service health check.

**Response:**
```json
{
    "status": "healthy",
    "database": "connected",
    "total_records": 150,
    "timestamp": "2024-01-01T10:30:00"
}
```

## Setup

1. Install dependencies: `pip install -r requirements.txt`
2. Create a `.env` file with your Anthropic API key:
   ```
   ANTHROPIC_API_KEY=your_api_key_here
   ```
3. Run the server: `python -m uvicorn src.main:app --reload`
4. Access the API documentation at: http://localhost:8000/docs

## Usage

### FastAPI Server
```bash
# Run the server
python -m uvicorn src.main:app --reload

# Or use the main.py directly
python src/main.py
```

### CLI Chat Interface
```bash
python src/cli_chat.py
```

### API Examples
```bash
# Send chat message
curl -X POST "http://localhost:8000/chat" \
     -H "Content-Type: application/json" \
     -d '{"message": "What is AI?"}'

# Get chat history
curl "http://localhost:8000/history?limit=10"

# Get database stats
curl "http://localhost:8000/stats"

# Check health
curl "http://localhost:8000/health"
```

## Testing

Run the test suite with:
```bash
pytest tests/ -v
```

## Database Location

- Database file: `chat_history.db` (created automatically in the project root)
- Backup your database file to preserve chat history
- Use SQLite browser tools to inspect database contents

## License

MIT
