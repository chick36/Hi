
import os
import sys
from unittest.mock import MagicMock, patch

# Add current directory to path
sys.path.append(os.getcwd())

# Set dummy env var to prevent LLM client init failure if it checks early
os.environ['MAIN_APP_URL'] = 'https://mock-api.com/'

from agent import process_query
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatResult, ChatGeneration

def mock_llm_invoke(self, messages, **kwargs):
    # Extract the system prompt to verify context
    system_prompt = ""
    user_prompt = ""
    for m in messages:
        if m.type == 'system':
            system_prompt = m.content
        elif m.type == 'human':
            user_prompt = m.content
            
    print(f"    [DEBUG] System Prompt contains RAG? {'CONTEXT FROM KNOWLEDGE BASE' in system_prompt}")
    print(f"    [DEBUG] System Prompt contains Telemetry? {'REAL-TIME MACHINE TELEMETRY' in system_prompt}")
    
    # Print a snippet of the context to verify details
    print("    [DEBUG] Context Snippet (First 500 chars):")
    print(f"    {system_prompt[:500]}...")
    if "Weekly Average Metrics" in system_prompt:
        print("    [DEBUG] Weekly metrics found in prompt.")
    if "Water Level:" in system_prompt:
        print("    [DEBUG] Current Water Level found in prompt.")
        
    # Return a mock response
    return ChatResult(generations=[ChatGeneration(message=AIMessage(content=f"Mock Response for: {user_prompt}"))])

def run_test(name, query):
    print(f"\n--- TEST: {name} ---")
    print(f"Query: {query}")
    try:
        # Patch the CustomChatModel._generate method
        with patch('langchain_llm_client.CustomChatModel._generate', side_effect=mock_llm_invoke, autospec=True):
            result = process_query(query)
            print("Response:", result['response'])
    except Exception as e:
        print("ERROR:", e)
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    # Test 1: RAG (Error Codes)
    run_test("RAG - Error Code", "What does error code LOW_WATER mean?")

    # Test 2: Telemetry (Current Stats)
    run_test("Telemetry - Avg Temp", "What is the average temperature?")

    # Test 3: Aggregation (Weekly)
    run_test("Telemetry - Weekly", "Show me the weekly average temperatures.")

    # Test 4: Maintenance (Health)
    run_test("Maintenance Check", "Is the machine healthy?")

    # Test 5: Out of Scope
    run_test("Out of Scope", "Who won the World Cup?")
