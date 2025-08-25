"""
Command-line chat interface that uses the database logging service.
"""

import os
import requests
from dotenv import load_dotenv
from main import ChatService

def cli_chat():
    """Interactive CLI chat interface."""
    load_dotenv()
    
    api_key = os.getenv("MISTRAL_API_KEY")
    if not api_key:
        print("Error: MISTRAL_API_KEY not found in environment variables")
        return
    
    chat_service = ChatService(api_key)
    
    print("=== Chat Database Logger CLI ===")
    print("All conversations are saved to SQLite database.")
    print("Commands: 'quit' to exit, 'history' to see recent chats, 'stats' for database stats")
    print("-" * 50)
    
    while True:
        try:
            user_input = input("\nYou: ").strip()
            
            if user_input.lower() in ['quit', 'exit', 'q']:
                print("Goodbye!")
                break
            elif user_input.lower() == 'history':
                history = chat_service.db.get_recent_history(10)
                print("\n--- Recent Chat History ---")
                for item in history:
                    print(f"[{item['timestamp']}] User: {item['prompt'][:50]}...")
                    print(f"{'':21} AI: {item['response'][:50]}...")
                    print(f"{'':21} Tokens: {item['tokens_used']}")
                    print("-" * 40)
                continue
            elif user_input.lower() == 'stats':
                stats = chat_service.db.get_stats()
                print(f"\n--- Database Statistics ---")
                print(f"Total records: {stats['total_records']}")
                print(f"Total tokens used: {stats['total_tokens']:,}")
                print(f"Recent activity (24h): {stats['recent_activity_24h']}")
                print("--- End Stats ---")
                continue
            elif not user_input:
                print("Please enter a message.")
                continue
            
            # Process chat message
            response = chat_service.chat(user_input)
            print(f"\nAssistant: {response.response}")
            print(f"[Tokens: {response.tokens_used}, Saved at: {response.timestamp}]")
            
        except KeyboardInterrupt:
            print("\n\nGoodbye!")
            break
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    cli_chat()
