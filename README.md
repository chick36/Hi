# IoT Coffee Machine Agent - Development Guide

## 📖 Table of Contents

1. [🚀 Quick Start](#-quick-start) - Essential basics to get started
2. [💻 Development Guide](#-development-guide) - Build your agent effectively
3. [🐛 Testing & Debugging](#-testing--debugging) - Test and troubleshoot
4. [📋 Reference](#-reference) - Quick lookup and checklist

---

## 🚀 Quick Start

### Overview

Welcome to your development environment! You'll be working in a dedicated container where you can develop, test, and debug your IoT Coffee Machine monitoring agent.

### Your Development Environment

You're working in a **secure, isolated container** with all the tools and resources you need.

#### Container File Structure

```
/home/ubuntu/agent_app/
├── agent.py                   ✏️  WRITABLE - Your agent implementation (MAIN FILE)
├── app.py                     🔒 READ-ONLY - Flask API server (handles test execution)
├── llm_client.py              🔒 READ-ONLY - LLM client for AI calls
├── langchain_llm_client.py    🔒 READ-ONLY - LangChain LLM client
├── resources/                 🔒 READ-ONLY - Knowledge base and data files
│   ├── faq.md                    (Coffee machine FAQs)
│   ├── error_codes.md            (Error code reference)
│   ├── troubleshooting.md        (Troubleshooting guides)
│   └── telemetry_data.json       (Real-time device metrics)
├── container_app.log  📋 Log file (auto-created when app runs)
└── backup/            📁 Backup folder (created on container restart)
```

#### File Permissions

- **✏️ WRITABLE**: You can edit these files
  - `agent.py` - Your main implementation file
  - Any new files or folders you create

- **🔒 READ-ONLY**: You can read but not modify these files
  - `app.py`, `llm_client.py`, `langchain_llm_client.py`
  - All files in `resources/`

> **💡 Note**: You can create any new files or folders in the container - they will all have read/write/execute permissions!

---

### Your Task: Implement `process_query()`

#### Required Function

Your agent **must** implement a module-level function called `process_query()` in `agent.py`.

```python
def process_query(query: str) -> Dict[str, Any]:
    """
    Process a query and return a response.

    Args:
        query (str): The input query from the test case

    Returns:
        dict: Response dictionary with 'response' and 'metadata' keys
    """
    pass
```

#### How It Works

When you click "Run Test" in the UI:

1. **Test input is sent** to your container's Flask API (`app.py`)
2. **`app.py` loads your `agent.py`** and calls `process_query(input)`
3. **Your function processes** the query and returns a response
4. **Response is displayed** in the UI and evaluated

#### Input Examples

Your function will receive queries like:
- `"What is the current water level?"`
- `"How do I fix error code E301?"`
- `"What are the maintenance requirements?"`
- `"Show me temperature and pressure readings"`

#### Required Output Format

Your function **must** return a dictionary with this structure:

```python
{
    'response': str,      # Your agent's answer (REQUIRED - THIS IS EVALUATED)
    'metadata': {         # OPTIONAL - For logging only, NOT evaluated
        'sources': list   # List of source files used
    }
}
```

> **⚠️ CRITICAL**: Only the `'response'` text is evaluated for scoring!
>
> The `'metadata'` dictionary is for your debugging and logging only.
>
> **If you want credit for citations, include them in the `'response'` text.**

#### Complete Example

```python
# agent.py

import json
from typing import Dict, Any
from pathlib import Path

def process_query(query: str) -> Dict[str, Any]:
    """Process a query and return a response"""

    # Example: Simple water level query
    if "water level" in query.lower():
        # Load telemetry data
        with open("resources/telemetry_data.json", "r") as f:
            data = json.load(f)

        # Get latest reading
        latest = data[0]
        water_level = latest["metrics"]["water_level"]

        return {
            'response': f"The current water level is {water_level}%.",
            'metadata': {
                'sources': ['telemetry_data.json']
            }
        }

    return {
        'response': "I can help with coffee machine queries.",
        'metadata': {
            'sources': []
        }
    }
```

---

### Available Resources

#### Knowledge Base Files

All resources are in the `/home/ubuntu/agent_app/resources/` directory:

1. **faq.md** - Frequently asked questions
   - Maintenance schedules
   - General operation questions
   - Common issues

2. **error_codes.md** - Complete error code reference
   - Error code definitions
   - Severity levels
   - Categories

3. **troubleshooting.md** - Step-by-step troubleshooting
   - Resolution procedures
   - Diagnostic steps
   - Maintenance instructions

4. **telemetry_data.json** - Real-time device metrics
   - Water/bean/milk levels
   - Temperature and pressure
   - Error codes and status
   - Timestamps and device info

---

### ⚠️ IMPORTANT: LLM Usage Policy

**DO NOT Use External API Keys**

You **MUST NOT** use external LLM API keys (OpenAI, Anthropic, Google, etc.) in your solution. All LLM functionality must go through the provided clients:

✅ **Allowed**:
- `CustomChatModel` from `langchain_llm_client` (recommended for LangChain)
- `make_llm_call()` from `llm_client` (for direct calls)

❌ **NOT Allowed**:
- OpenAI API keys (`openai.ChatCompletion`, `ChatOpenAI` with api_key)
- Anthropic API keys (`anthropic.Anthropic`, direct Claude API calls)
- Google/Gemini API keys
- Any other external LLM service

**Why This Restriction?**
- The provided clients handle authentication, validation, and quota tracking
- Your solution will be evaluated in a sandboxed environment without internet access
- External API calls will fail during evaluation
- Using external APIs violates the assessment policy

**Example - What NOT to Do:**
```python
# ❌ WRONG - This will fail evaluation
import openai
openai.api_key = "sk-..."  # Don't do this!
response = openai.ChatCompletion.create(...)

# ❌ WRONG - This will also fail
from langchain_openai import ChatOpenAI
llm = ChatOpenAI(api_key="sk-...")  # Don't do this!
```

**Example - Correct Approach:**
```python
# ✅ CORRECT - Use provided CustomChatModel
from langchain_llm_client import CustomChatModel
llm = CustomChatModel()  # No API key needed!

# ✅ CORRECT - Or use direct LLM client
from llm_client import make_llm_call
response = make_llm_call(system_prompt="...", user_prompt="...")
```

**Note**: The provided LLM clients automatically handle all authentication, validation, and quota management. You don't need any API keys!

---

## 💻 Development Guide

### Using the LLM Client

#### LLM Usage Quota

**Development Quota**: You have a **300 LLM call limit** during development and testing.

**Quota Display**: View your remaining calls in the UI header (e.g., "295/300 LLM Calls Available").

**Development vs. Submission**:
- **During Development** (Run Test): 300-call limit is enforced
- **During Final Submission** (Submit Test): Quota is bypassed - unlimited calls for evaluation

**When Quota is Exceeded**:
- During development: New LLM calls return error "LLM quota exceeded (300/300)"
- Tests can still run, but agent cannot make new LLM calls
- During final submission: Quota is bypassed automatically

#### Option 1: Direct LLM Call (Simple)

Use this for straightforward LLM interactions:

```python
from llm_client import make_llm_call

response = make_llm_call(
    system_prompt="You are a coffee machine support agent.",
    user_prompt="How do I fix error E301?"
)

if response['success']:
    llm_answer = response['response']
```

#### Option 2: LangChain Integration (Recommended)

For building sophisticated AI agents, we provide a **LangChain-compatible LLM client**.

**Why Use LangChain?**
- Build complex chains and agents with minimal code
- Use `ChatPromptTemplate` for structured prompts
- Access LangChain's ecosystem of tools and integrations
- Automatic message formatting and state management

**Import the LangChain-Compatible Model:**

```python
from langchain_llm_client import CustomChatModel, create_llm
```

**Quick Start - Basic Usage:**

```python
from langchain_llm_client import CustomChatModel
from langchain_core.messages import SystemMessage, HumanMessage

# Initialize the model
llm = CustomChatModel()

# Use directly with messages
messages = [
    SystemMessage(content="You are a coffee machine support agent."),
    HumanMessage(content="What should I do if I see error E301?")
]

response = llm.invoke(messages)
print(response.content)  # Access the response text
```

**Using ChatPromptTemplate (Recommended):**

```python
from langchain_core.prompts import ChatPromptTemplate
from langchain_llm_client import CustomChatModel

# Create a prompt template
prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a helpful coffee machine assistant. Use the following context: {context}"),
    ("human", "{question}")
])

# Create chain using LCEL (LangChain Expression Language)
llm = CustomChatModel()
chain = prompt | llm

# Invoke the chain
response = chain.invoke({
    "context": "The water level is at 45%",
    "question": "What is the current water level?"
})

print(response.content)
```

<details>
<summary><b>Click to expand: Advanced LangChain Features</b></summary>

**Key Features:**
- ✅ Full LangChain compatibility (chains, agents, tools)
- ✅ Works with `ChatPromptTemplate` and LCEL
- ✅ Automatic prompt validation through HirePro
- ✅ LLM quota tracking and monitoring
- ✅ Rich metadata (tokens, cost, execution time)
- ✅ Test context preservation for evaluation

**Access Response Metadata:**

```python
result = llm.invoke(messages)

# Access the response
print(result.content)

# Access metadata (tokens, cost, etc.)
generation_info = result.response_metadata
print(f"Tokens used: {generation_info.get('tokens_used', 0)}")
print(f"Cost: ${generation_info.get('cost_estimate', 0.0)}")
print(f"Model: {generation_info.get('model_used', 'unknown')}")
```

**When to Use Each Approach:**
- **`make_llm_call()`**: Simple one-off LLM calls, straightforward queries
- **`CustomChatModel`**: Complex agents with chains, multi-step reasoning, or RAG patterns

</details>

---

### Development Workflow

#### 1. Edit Your Code

Use the **Code Editor** tab to edit `agent.py`:
- Write your implementation
- Code is automatically saved as you type

#### 2. Test Your Code

Use the **Test Cases** tab to run tests:
- Click "▶ Run" on individual test cases
- Click "▶ Run All" to test all cases at once
- View results immediately in the UI

#### 3. Debug with Logs

Check `container_app.log` for debugging:

```python
# Add logging to your agent.py
import logging

logging.basicConfig(
    filename='container_app.log',
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def process_query(query: str) -> Dict[str, Any]:
    logger.info(f"Processing query: {query}")
    # Your implementation
    logger.debug(f"Retrieved data: {data}")
    return {'response': response, 'metadata': {'sources': sources}}
```

View logs in VS Code terminal (click Terminal → New Terminal in the menu).

#### 4. Open the Integrated Terminal

**Keyboard Shortcuts:**
- **Windows/Linux**: Press `Ctrl + Shift + C` or click the hamburger menu (☰) → Terminal → New Terminal
- **macOS**: Press `Cmd + Shift + C` or click the hamburger menu (☰) → Terminal → New Terminal

Use VS Code's integrated terminal for development:
- Install Python extensions for better development experience
- Use integrated debugger to step through code
- Test your code directly before running through the UI

#### 5. Installing Additional Python Packages

If you need to install additional Python packages for your implementation:

**Open a new terminal** (using the keyboard shortcuts above), then use `pip install`:

```bash
# Example: Install a specific package
pip install package-name

# Example: Install multiple packages
pip install package1 package2 package3

# Example: Install with specific version
pip install package-name==1.2.3
```

**Important Notes:**
- ✅ Packages are installed **per-container** and persist until container restart
- ✅ No internet restrictions - you can install any public package from PyPI
- ✅ Installation is fast (usually 5-30 seconds)
- ⚠️ After container restart, you'll need to reinstall custom packages
- 💡 Many common packages are already pre-installed in the container

**Verify installation:**
```bash
pip list | grep package-name
```

#### 6. Cache Directory Configuration (For RAG/Embeddings)

If you're using **HuggingFace embeddings**, **ChromaDB**, or other libraries that download models, you need to configure the cache directory to avoid permission errors.

**Why is this needed?**

By default, these libraries try to cache downloaded models in `/root/.cache/`, but the `ubuntu` user running your agent doesn't have permission to access that directory.

**When to configure this:**
- ✅ Using `sentence-transformers` or HuggingFace embeddings
- ✅ Using ChromaDB vector store
- ✅ Using any ML models that need to download files
- ❌ Not needed if only using the provided LLM clients (`llm_client`, `langchain_llm_client`)

**How to configure:**

Your starter `agent.py` includes commented cache configuration code at the top. **Uncomment these lines** (they're around lines 20-36):

```python
# Uncomment these lines in your agent.py:
if os.path.exists("/home/ubuntu"):
    cache_dir = "/home/ubuntu/.cache/chromadb"
    home_dir = "/home/ubuntu"
else:
    cache_dir = "/tmp/chromadb_agent_cache"
    home_dir = os.path.expanduser("~")

os.makedirs(cache_dir, exist_ok=True)

os.environ['HF_HOME'] = cache_dir
os.environ['SENTENCE_TRANSFORMERS_HOME'] = cache_dir
os.environ['TRANSFORMERS_CACHE'] = cache_dir
os.environ['TORCH_HOME'] = cache_dir
os.environ['XDG_CACHE_HOME'] = cache_dir
os.environ['HUGGINGFACE_HUB_CACHE'] = cache_dir
os.environ['HOME'] = home_dir
```

**Important:**
- ⚠️ This code must be at the **top of your file**, BEFORE importing libraries that use caching
- ⚠️ If you add this after imports, it won't work - the libraries set cache location at import time
- ✅ The commented code is already in the correct position in your starter file

**What if I forget this?**

You'll see errors like:
```
PermissionError: [Errno 13] Permission denied: '/root/.cache/...'
```

If you see this error, uncomment the cache configuration lines in `agent.py` and restart your test.

---

### Important Files and Behaviors

#### Log File: `container_app.log`

- **Auto-created** when the Flask app starts
- Contains all application logs
- Your custom logging outputs here
- **Useful for debugging** test failures

**Example log entries:**
```
2025-10-03 10:15:23 - agent - INFO - Processing query: What is the water level?
2025-10-03 10:15:24 - agent - DEBUG - Loaded telemetry data: 100 entries
2025-10-03 10:15:24 - agent - INFO - Response generated successfully
```

#### Backup Files on Container Restart

**What happens when the container is reinitialized:**

1. **Your current files are backed up** to `backup/` folder
2. **Fresh starter code** is copied to `agent.py`
3. **Your old work is preserved** in `backup/agent_YYYYMMDD_HHMMSS.py`

**Example backup structure:**
```
backup/
├── agent_20251003_101523.py  (Your previous implementation)
├── agent_20251003_143012.py  (Earlier version)
└── [other custom files]       (Any other files you created)
```

> **💡 TIP**: Always check the `backup/` folder if you need to recover previous work after a container restart!

**When Container Reinitialization Happens:**
- You request support team to reset the environment
- Container health checks fail

**Best Practice**: Regularly save important work and test frequently!

---

## 🐛 Testing & Debugging

### Local Testing in Terminal

Test your function directly in Python using the integrated terminal:

```python
# Create a test file: test_agent.py (in /home/ubuntu/agent_app/)
from agent import process_query

# Test case 1
print("Test 1: Water level query")
result = process_query("What is the current water level?")
print(f"Response: {result['response']}\n")

# Test case 2
print("Test 2: Error code query")
result = process_query("How do I fix error code E301?")
print(f"Response: {result['response']}\n")
```

Run it:
```bash
cd /home/ubuntu/agent_app
python test_agent.py
```

### UI Testing

1. Go to **Test Cases** tab
2. Click "▶ Run" on a test case
3. View response and evaluation results
4. Iterate based on feedback

---

### Common Mistakes to Avoid

#### ❌ Wrong: Returning only a string

```python
def process_query(query: str) -> str:
    return "The water level is 85%."  # Works but not recommended
```

#### ❌ Wrong: Wrong key names

```python
def process_query(query: str) -> Dict[str, Any]:
    return {
        'answer': "...",      # Should be 'response'
        'source': ['...']     # Should be 'sources' (plural)
    }
```

#### ❌ Wrong: Class method instead of module function

```python
class MyAgent:
    def process_query(self, query):  # This won't work!
        pass
```

#### ✅ Correct: Module-level function with dict return

```python
def process_query(query: str) -> Dict[str, Any]:
    return {
        'response': "The water level is 85%.",
        'metadata': {
            'sources': ['telemetry_data.json']
        }
    }
```

---

### Tips for Success

1. **Start Simple**: Get basic queries working first, then add complexity
2. **Use Logging**: Add logging statements to debug test failures
3. **Test Incrementally**: Test after each feature implementation
4. **Read Resources**: Understand the structure of knowledge base files
5. **Check Backups**: If container restarts, check `backup/` folder
6. **Monitor Logs**: Use `container_app.log` for troubleshooting
7. **Manage Quota**: Be mindful of your 300 LLM call limit during development

---

## 📋 Reference

### Summary Checklist

1. ✅ **Implement** `process_query(query: str) -> Dict[str, Any]` in `agent.py`
2. ✅ **Return** a dict with `'response'` key containing your answer
3. ✅ **Optionally include** `'metadata'` with `'sources'` list
4. ✅ **Use resources** in `/home/ubuntu/agent_app/resources/` directory
5. ✅ **Use only provided LLM clients** - No external API keys!
6. ✅ **Test frequently** using the Test Cases tab
7. ✅ **Check logs** in `container_app.log` for debugging
8. ✅ **Remember backups** are saved to `backup/` on container restart

---

### Next Steps

1. ✅ Read the **Problem Statement** tab to understand requirements
2. ✅ Explore the **Resources** tab to see available knowledge base files
3. ✅ Review public **Test Cases** to understand expected behavior
4. ✅ Start implementing your `process_query()` function in `agent.py`
5. ✅ Test with the "Run Test" buttons and iterate
6. ✅ Submit when ready using the "Submit Test" button

---

Good luck! 🚀☕
