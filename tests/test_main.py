import pytest
import os
import sqlite3
import tempfile
from unittest.mock import patch, Mock
from fastapi.testclient import TestClient
import sys
sys.path.append('src')
from main import app, DatabaseManager, ChatService

@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        temp_path = f.name
    
    db = DatabaseManager(temp_path)
    yield db, temp_path
    
    # Cleanup
    os.unlink(temp_path)

@pytest.fixture
def client():
    """FastAPI test client."""
    return TestClient(app)

class TestDatabaseManager:
    
    def test_init_database(self, temp_db):
        """Test database initialization."""
        db, db_path = temp_db
        
        # Check that table exists
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = [row[0] for row in cursor.fetchall()]
            assert 'chat_history' in tables
    
    def test_save_and_retrieve_chat_turn(self, temp_db):
        """Test saving and retrieving chat turns."""
        db, _ = temp_db
        
        # Save a chat turn
        record_id = db.save_chat_turn(
            prompt="Hello",
            response="Hi there!",
            tokens_used=10
        )
        
        assert record_id > 0
        
        # Retrieve history
        history = db.get_recent_history(limit=1)
        assert len(history) == 1
        
        record = history[0]
        assert record['id'] == record_id
        assert record['prompt'] == "Hello"
        assert record['response'] == "Hi there!"
        assert record['tokens_used'] == 10
        assert record['timestamp'] is not None
    
    def test_get_stats(self, temp_db):
        """Test database statistics."""
        db, _ = temp_db
        
        # Initially empty
        stats = db.get_stats()
        assert stats['total_records'] == 0
        assert stats['total_tokens'] == 0
        
        # Add some records
        db.save_chat_turn("Test 1", "Response 1", 5)
        db.save_chat_turn("Test 2", "Response 2", 10)
        
        stats = db.get_stats()
        assert stats['total_records'] == 2
        assert stats['total_tokens'] == 15

class TestChatService:
    
    def test_estimate_tokens(self, temp_db):
        """Test token estimation."""
        db, _ = temp_db
        service = ChatService("test_key")
        service.db = db
        
        # Test token estimation
        tokens = service.estimate_tokens("Hello world")
        assert tokens == len("Hello world") // 4
    
    @patch('main.requests.post')
    def test_chat_success(self, mock_post, temp_db):
        """Test successful chat interaction."""
        db, _ = temp_db
        service = ChatService("test_key")
        service.db = db
        
        # Mock successful API response
        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {
            "content": [{"text": "Hello! How can I help you?"}]
        }
        mock_post.return_value = mock_response
        
        # Test chat
        response = service.chat("Hello")
        
        assert response.response == "Hello! How can I help you?"
        assert response.tokens_used > 0
        assert response.timestamp is not None
        
        # Verify saved to database
        history = service.db.get_recent_history(1)
        assert len(history) == 1
        assert history[0]['prompt'] == "Hello"

class TestFastAPIEndpoints:
    
    @patch('main.ChatService')
    def test_chat_endpoint_success(self, mock_chat_service, client):
        """Test successful chat endpoint."""
        # Mock chat service
        mock_service = Mock()
        mock_response = Mock()
        mock_response.response = "Hello!"
        mock_response.tokens_used = 10
        mock_response.timestamp = "2024-01-01T10:00:00"
        mock_service.chat.return_value = mock_response
        mock_chat_service.return_value = mock_service
        
        # Override the global chat_service
        with patch('main.chat_service', mock_service):
            response = client.post("/chat", json={"message": "Hello"})
            
            assert response.status_code == 200
            data = response.json()
            assert data["response"] == "Hello!"
            assert data["tokens_used"] == 10
    
    def test_chat_endpoint_empty_message(self, client):
        """Test chat endpoint with empty message."""
        with patch('main.chat_service', Mock()):
            response = client.post("/chat", json={"message": ""})
            assert response.status_code == 400
    
    @patch('main.ChatService')
    def test_history_endpoint(self, mock_chat_service, client):
        """Test history endpoint."""
        # Mock chat service
        mock_service = Mock()
        mock_service.db.get_recent_history.return_value = [
            {
                "id": 1,
                "prompt": "Hello",
                "response": "Hi!",
                "tokens_used": 5,
                "timestamp": "2024-01-01 10:00:00"
            }
        ]
        mock_chat_service.return_value = mock_service
        
        with patch('main.chat_service', mock_service):
            response = client.get("/history")
            
            assert response.status_code == 200
            data = response.json()
            assert len(data) == 1
            assert data[0]["prompt"] == "Hello"
    
    def test_health_endpoint(self, client):
        """Test health check endpoint."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "timestamp" in data
