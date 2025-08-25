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

## Example Usage

### CLI Chat Session
```
=== Chat Database Logger CLI ===
All conversations are saved to SQLite database.
Commands: 'quit' to exit, 'history' to see recent chats, 'stats' for database stats
--------------------------------------------------

You: Hii

Assistant: Hello! How can I help you today?
[Tokens: 8, Saved at: 2025-08-25T17:31:30.771965]

You: weather

Assistant: It appears you did not ask a specific question about the weather. To help you better, could you please specify the location and the type of weather information you are looking for? For example, "What is the current weather in New York City?" or "Will it rain in London tomorrow?" I'm here to help!
[Tokens: 76, Saved at: 2025-08-25T17:31:39.194458]

You: tell me a joke

Assistant: Sure, here's a classic one for you:

Why don't scientists trust atoms?

Because they make up everything!

I hope that brings a smile to your face! If you're in need of more jokes or just want to chat, feel free to ask!
[Tokens: 58, Saved at: 2025-08-25T17:32:08.322780]
```

### API Server
```bash
# Start the server
python src/main.py

# In another terminal, test the API:
curl -X POST "http://localhost:8000/chat" ^
     -H "Content-Type: application/json" ^
     -d "{\"message\": \"Hello, how are you?\"}"
```

### View Chat History
```bash
# Using the CLI
python src/cli_chat.py
# Then type 'history' to see recent chats
# Or 'stats' to see usage statistics

# Or via API
curl "http://localhost:8000/history?limit=5"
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
