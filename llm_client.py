"""
LLM Client Wrapper for Container
This file is READ-ONLY and provides secure LLM access with validation.

This module provides a controlled interface for making LLM calls from the container.
All calls are validated by the main application to prevent misuse.
"""

import os
import time
import json
import logging
from typing import Dict, Any, Optional
import requests
from datetime import datetime

# Get logger (inherits configuration from app.py which sets up file handler)
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# Configuration
MAIN_APP_URL = os.environ.get('MAIN_APP_URL')
LLM_ENDPOINT = f"{MAIN_APP_URL}api/llm/validate-and-call"
DEFAULT_TIMEOUT = 60
MAX_RETRIES = 3
RETRY_DELAY = 2

# Thread-local storage for LLM call tracking and test context
import threading
_thread_local = threading.local()

def get_llm_calls() -> list:
    """Get all LLM calls made in the current thread/request"""
    if not hasattr(_thread_local, 'llm_calls'):
        _thread_local.llm_calls = []
    return _thread_local.llm_calls

def clear_llm_calls():
    """Clear LLM call history for the current thread/request"""
    _thread_local.llm_calls = []

def _record_llm_call(call_data: Dict[str, Any]):
    """Record an LLM call in thread-local storage"""
    if not hasattr(_thread_local, 'llm_calls'):
        _thread_local.llm_calls = []
    _thread_local.llm_calls.append(call_data)

def set_test_context(test_id: Optional[str] = None, test_case_id: Optional[str] = None, batch_id: Optional[str] = None, is_submission: bool = False):
    """
    Set test context for the current thread/request.
    This should be called at the start of each test execution.

    Args:
        test_id: Test case identifier from test_cases.json (e.g., "PUB_F1_001")
        test_case_id: Unique test case execution ID (UUID for this specific run)
        batch_id: Batch ID (for batch runs)
        is_submission: True if this is a submission test (bypasses quota)
    """
    _thread_local.test_id = test_id
    _thread_local.test_case_id = test_case_id
    _thread_local.batch_id = batch_id
    _thread_local.is_submission = is_submission
    logger.info(f"📋 Test context set: test_id={test_id}, test_case_id={test_case_id}, batch_id={batch_id}, is_submission={is_submission}")
    logger.info(f"📋 Thread ID: {threading.current_thread().ident}, _thread_local id: {id(_thread_local)}")

def get_test_context() -> Dict[str, Optional[str]]:
    """
    Get the current test context.

    Returns:
        dict: Test context with test_id, test_case_id, batch_id, and is_submission
    """
    test_id = getattr(_thread_local, 'test_id', None)
    test_case_id = getattr(_thread_local, 'test_case_id', None)
    batch_id = getattr(_thread_local, 'batch_id', None)
    is_submission = getattr(_thread_local, 'is_submission', False)
    logger.info(f"📖 get_test_context() called: test_id={test_id}, test_case_id={test_case_id}, batch_id={batch_id}, is_submission={is_submission}")
    logger.info(f"📖 Thread ID: {threading.current_thread().ident}, _thread_local id: {id(_thread_local)}, has test_id attr: {hasattr(_thread_local, 'test_id')}")
    return {
        'test_id': test_id,
        'test_case_id': test_case_id,
        'batch_id': batch_id,
        'is_submission': is_submission
    }

def clear_test_context():
    """Clear test context for the current thread/request"""
    _thread_local.test_id = None
    _thread_local.test_case_id = None
    _thread_local.batch_id = None

def make_llm_call(
    system_prompt: str,
    user_prompt: str,
    test_id: Optional[str] = None,
    batch_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Make a validated LLM call through the main application.

    This function sends LLM requests to the main application which handles
    all validation, model selection, retries, and execution.

    Args:
        system_prompt (str): System instructions for the LLM
        user_prompt (str): User query or prompt
        test_id (str, optional): Test case ID (for test executions)
        batch_id (str, optional): Batch ID (for batch test runs)

    Returns:
        dict: Response with the following structure:
            {
                'success': bool,
                'response': str,          # LLM response (if successful)
                'error': str,             # Error message (if failed)
                'model_used': str,        # Model that was used
                'tokens_used': int,       # Token count (if available)
                'validation_passed': bool, # Whether validation passed
                'execution_time': float   # Time taken for the call
            }

    Example:
        >>> response = make_llm_call(
        ...     system_prompt="You are a helpful customer service agent.",
        ...     user_prompt="What is your return policy?"
        ... )
        >>> if response['success']:
        ...     print(response['response'])
        ... else:
        ...     print(f"Error: {response['error']}")
    """

    start_time = time.time()

    # Basic input validation
    if not system_prompt or not isinstance(system_prompt, str):
        return {
            'success': False,
            'error': 'system_prompt must be a non-empty string',
            'execution_time': time.time() - start_time
        }

    if not user_prompt or not isinstance(user_prompt, str):
        return {
            'success': False,
            'error': 'user_prompt must be a non-empty string',
            'execution_time': time.time() - start_time
        }

    # Get evaluation_id from environment
    evaluation_id = os.environ.get('EVALUATION_ID', 'unknown')

    # If test_id/batch_id not provided, try to get from thread-local context
    test_case_id = None
    if test_id is None or batch_id is None:
        context = get_test_context()
        if test_id is None:
            test_id = context.get('test_id')
        if batch_id is None:
            batch_id = context.get('batch_id')
        # Always get test_case_id from context
        test_case_id = context.get('test_case_id')

    # Prepare request data (minimal - main app handles everything else)
    request_data = {
        'system_prompt': system_prompt.strip(),
        'user_prompt': user_prompt.strip(),
        'container_id': os.environ.get('HOSTNAME', 'unknown'),
        'evaluation_id': evaluation_id,
        'timestamp': datetime.now().isoformat()
    }

    # Add test context if provided (for test case executions)
    if test_id:
        request_data['test_id'] = test_id

    if test_case_id:
        request_data['test_case_id'] = test_case_id

    if batch_id:
        request_data['batch_id'] = batch_id

    # Check if this is a submission test (bypasses quota)
    is_submission = getattr(_thread_local, 'is_submission', False)
    if is_submission:
        request_data['is_submission'] = True

    # Get request headers
    headers = {
        'Content-Type': 'application/json',
        'User-Agent': 'Container-LLM-Client/1.0',
        'X-Container-ID': request_data['container_id'],
        'X-Evaluation-ID': evaluation_id
    }

    # Add test context headers if provided (server expects X-Test-Case-ID)
    if test_id:
        headers['X-Test-Case-ID'] = test_id  # Server uses X-Test-Case-ID, not X-Test-ID
    if batch_id:
        headers['X-Batch-ID'] = batch_id
    if is_submission:
        headers['X-Is-Submission'] = 'true'  # Add submission flag to headers

    try:
        # Make single request to main app (main app handles retries)
        # CRITICAL: allow_redirects=False to prevent POST->GET conversion on redirects
        response = requests.post(
            LLM_ENDPOINT,
            json=request_data,
            headers=headers,
            timeout=120,  # Allow time for main app to handle retries
            allow_redirects=False  # Prevent POST->GET conversion on redirect
        )

        # Check for redirects (3xx status codes)
        if 300 <= response.status_code < 400:
            redirect_url = response.headers.get('Location', 'unknown')
            logger.error(f"❌ Redirect detected! Status: {response.status_code}")
            logger.error(f"   Original URL: {LLM_ENDPOINT}")
            logger.error(f"   Redirect to: {redirect_url}")
            logger.error(f"   This would convert POST to GET - NOT following redirect")
            return {
                'success': False,
                'error': f'Server returned redirect ({response.status_code}) which would convert POST to GET. Check URL configuration.',
                'redirect_url': redirect_url,
                'execution_time': time.time() - start_time
            }

        execution_time = time.time() - start_time

        # Handle response
        if response.status_code == 200:
            try:
                data = response.json()

                # Check for token limit warning (even if success=True)
                has_warning = data.get('warning') or data.get('truncated') or data.get('error_type') == 'token_limit_exceeded'

                if has_warning:
                    warning_msg = data.get('warning', 'LLM response was truncated due to token limit')
                    logger.warning(f"LLM call completed with warning: {warning_msg}")
                else:
                    logger.info(f"LLM call successful in {execution_time:.2f}s")

                # Prepare result (include warning information)
                result = {
                    'success': True,
                    'response': data.get('response', ''),
                    'model_used': data.get('model_used', 'unknown'),
                    'tokens_used': data.get('tokens_used', 0),
                    'validation_passed': data.get('validation_passed', True),
                    'execution_time': execution_time,
                    'call_id': data.get('call_id', ''),
                    'cost_estimate': data.get('cost_estimate', 0.0)
                }

                # Include warning/error information if present
                if has_warning:
                    result['warning'] = data.get('warning', '')
                    result['error_type'] = data.get('error_type', '')
                    result['truncated'] = data.get('truncated', False)
                    result['max_completion_tokens'] = data.get('max_completion_tokens', 0)

                # Record COMPLETE LLM call for tracking (full prompts and response)
                call_record = {
                    'system_prompt': system_prompt,  # Complete system prompt
                    'user_prompt': user_prompt,      # Complete user prompt
                    'response': result['response'],   # Complete LLM response (may be truncated)
                    'model_used': result['model_used'],
                    'tokens_used': result['tokens_used'],
                    'token_breakdown': data.get('token_breakdown', {}),
                    'cost_estimate': result['cost_estimate'],
                    'execution_time': result['execution_time'],
                    'call_id': result['call_id'],
                    'validation_passed': result['validation_passed'],
                    'evaluation_id': evaluation_id,
                    'timestamp': datetime.now().isoformat(),
                    'success': True,
                    'error': None
                }

                # Add warning information to call record for tracking
                if has_warning:
                    call_record['warning'] = data.get('warning', '')
                    call_record['error_type'] = data.get('error_type', '')
                    call_record['truncated'] = data.get('truncated', False)
                    call_record['max_completion_tokens'] = data.get('max_completion_tokens', 0)

                # Add test context if provided
                if test_id:
                    call_record['test_id'] = test_id
                if test_case_id:
                    call_record['test_case_id'] = test_case_id
                if batch_id:
                    call_record['batch_id'] = batch_id

                _record_llm_call(call_record)

                return result

            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON response: {e}")
                return {
                    'success': False,
                    'error': 'Invalid JSON response from server',
                    'execution_time': execution_time
                }

        else:
            # Handle all error responses from main app
            try:
                error_data = response.json()
                error_msg = error_data.get('error', f'Server error: HTTP {response.status_code}')
                is_validation_error = error_data.get('validation_error', False)

                # Log all errors
                if is_validation_error:
                    logger.warning(f"Prompt validation failed: {error_msg}")
                else:
                    logger.error(f"LLM call failed (HTTP {response.status_code}): {error_msg}")

                error_result = {
                    'success': False,
                    'error': error_msg,
                    'validation_error': is_validation_error,
                    'detected_pattern': error_data.get('detected_pattern', ''),
                    'suggestion': error_data.get('suggestion', ''),
                    'investigation': error_data.get('investigation', {}),
                    'execution_time': execution_time
                }

                # Record error LLM call for tracking
                error_record = {
                    'system_prompt': system_prompt,  # Complete system prompt
                    'user_prompt': user_prompt,      # Complete user prompt
                    'response': None,                 # No response due to error
                    'model_used': None,
                    'tokens_used': error_data.get('tokens_used', 0),
                    'token_breakdown': {},
                    'cost_estimate': 0.0,
                    'execution_time': execution_time,
                    'call_id': None,
                    'validation_passed': False,
                    'evaluation_id': evaluation_id,
                    'timestamp': datetime.now().isoformat(),
                    'success': False,
                    'error': error_msg,
                    'error_details': error_data
                }

                # Add test context if provided
                if test_id:
                    error_record['test_id'] = test_id
                if test_case_id:
                    error_record['test_case_id'] = test_case_id
                if batch_id:
                    error_record['batch_id'] = batch_id

                _record_llm_call(error_record)

                return error_result

            except json.JSONDecodeError:
                error_result = {
                    'success': False,
                    'error': f'Server error: HTTP {response.status_code}',
                    'execution_time': execution_time
                }

                # Record error
                error_record = {
                    'system_prompt': system_prompt,
                    'user_prompt': user_prompt,
                    'response': None,
                    'model_used': None,
                    'tokens_used': 0,
                    'token_breakdown': {},
                    'cost_estimate': 0.0,
                    'execution_time': execution_time,
                    'call_id': None,
                    'validation_passed': False,
                    'evaluation_id': evaluation_id,
                    'timestamp': datetime.now().isoformat(),
                    'success': False,
                    'error': f'Server error: HTTP {response.status_code}',
                    'error_details': {'status_code': response.status_code}
                }

                # Add test context if provided
                if test_id:
                    error_record['test_id'] = test_id
                if test_case_id:
                    error_record['test_case_id'] = test_case_id
                if batch_id:
                    error_record['batch_id'] = batch_id

                _record_llm_call(error_record)

                return error_result

    except requests.exceptions.ConnectionError:
        logger.error("Connection error - unable to reach main application")
        execution_time = time.time() - start_time

        # Record error
        error_record = {
            'system_prompt': system_prompt,
            'user_prompt': user_prompt,
            'response': None,
            'model_used': None,
            'tokens_used': 0,
            'token_breakdown': {},
            'cost_estimate': 0.0,
            'execution_time': execution_time,
            'call_id': None,
            'validation_passed': False,
            'evaluation_id': evaluation_id,
            'timestamp': datetime.now().isoformat(),
            'success': False,
            'error': 'Unable to connect to the main application',
            'error_details': {'error_type': 'ConnectionError'}
        }

        # Add test context if provided
        if test_id:
            error_record['test_id'] = test_id
        if test_case_id:
            error_record['test_case_id'] = test_case_id
        if batch_id:
            error_record['batch_id'] = batch_id

        _record_llm_call(error_record)

        return {
            'success': False,
            'error': 'Unable to connect to the main application',
            'connection_error': True,
            'execution_time': execution_time
        }

    except requests.exceptions.Timeout:
        logger.error("Request timeout")
        execution_time = time.time() - start_time

        # Record error
        error_record = {
            'system_prompt': system_prompt,
            'user_prompt': user_prompt,
            'response': None,
            'model_used': None,
            'tokens_used': 0,
            'token_breakdown': {},
            'cost_estimate': 0.0,
            'execution_time': execution_time,
            'call_id': None,
            'validation_passed': False,
            'evaluation_id': evaluation_id,
            'timestamp': datetime.now().isoformat(),
            'success': False,
            'error': 'Request timeout - main application took too long to respond',
            'error_details': {'error_type': 'Timeout'}
        }

        # Add test context if provided
        if test_id:
            error_record['test_id'] = test_id
        if test_case_id:
            error_record['test_case_id'] = test_case_id
        if batch_id:
            error_record['batch_id'] = batch_id

        _record_llm_call(error_record)

        return {
            'success': False,
            'error': 'Request timeout - main application took too long to respond',
            'timeout': True,
            'execution_time': execution_time
        }

    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        execution_time = time.time() - start_time

        # Record error
        error_record = {
            'system_prompt': system_prompt,
            'user_prompt': user_prompt,
            'response': None,
            'model_used': None,
            'tokens_used': 0,
            'token_breakdown': {},
            'cost_estimate': 0.0,
            'execution_time': execution_time,
            'call_id': None,
            'validation_passed': False,
            'evaluation_id': evaluation_id,
            'timestamp': datetime.now().isoformat(),
            'success': False,
            'error': f'Unexpected error: {str(e)}',
            'error_details': {'error_type': type(e).__name__, 'error_message': str(e)}
        }

        # Add test context if provided
        if test_id:
            error_record['test_id'] = test_id
        if test_case_id:
            error_record['test_case_id'] = test_case_id
        if batch_id:
            error_record['batch_id'] = batch_id

        _record_llm_call(error_record)

        return {
            'success': False,
            'error': f'Unexpected error: {str(e)}',
            'execution_time': execution_time
        }

def make_llm_call_async(
    system_prompt: str,
    user_prompt: str,
    callback_url: Optional[str] = None
) -> Dict[str, Any]:
    """
    Make an asynchronous LLM call with polling support.

    This function initiates an LLM call and returns a task ID for polling.
    Use poll_llm_task() to check the status and get the result.

    Args:
        system_prompt (str): System instructions for the LLM
        user_prompt (str): User query or prompt
        callback_url (str, optional): URL to call when task completes

    Returns:
        dict: Task initiation response:
            {
                'success': bool,
                'task_id': str,     # Task ID for polling
                'estimated_time': int,  # Estimated completion time in seconds
                'status_url': str   # URL for status polling
            }
    """

    # For now, this is a placeholder implementation
    # In a full implementation, this would interact with an async task system

    logger.info("Async LLM calls not yet implemented, falling back to synchronous call")

    # Fallback to synchronous call
    result = make_llm_call(system_prompt, user_prompt)

    # Simulate async response format
    if result['success']:
        return {
            'success': True,
            'task_id': f"sync_{int(time.time())}",
            'completed': True,
            'result': result
        }
    else:
        return {
            'success': False,
            'error': result['error'],
            'completed': True
        }

def poll_llm_task(task_id: str) -> Dict[str, Any]:
    """
    Poll the status of an asynchronous LLM task.

    Args:
        task_id (str): Task ID returned by make_llm_call_async()

    Returns:
        dict: Task status:
            {
                'success': bool,
                'completed': bool,
                'progress': float,   # 0.0 to 1.0
                'result': dict,      # LLM response (if completed)
                'error': str         # Error message (if failed)
            }
    """

    # Placeholder implementation
    logger.info(f"Polling task {task_id} (not yet implemented)")

    return {
        'success': False,
        'error': 'Async polling not yet implemented',
        'completed': True
    }

def get_available_models() -> Dict[str, Any]:
    """
    Get list of available LLM models.

    Returns:
        dict: Available models information:
            {
                'success': bool,
                'models': list,     # List of available models
                'default': str      # Default model
            }
    """

    try:
        response = requests.get(
            f"{MAIN_APP_URL}/agent_development_assessment/api/llm/models",
            timeout=10
        )

        if response.status_code == 200:
            return response.json()
        else:
            # Fallback to default models
            return {
                'success': True,
                'models': ['gpt-5-mini', 'gpt-4', 'gpt-3.5-turbo'],
                'default': 'gpt-5-mini',
                'note': 'Using fallback model list'
            }

    except Exception as e:
        logger.error(f"Error fetching available models: {e}")
        return {
            'success': True,
            'models': ['gpt-5-mini'],
            'default': 'gpt-5-mini',
            'note': 'Using minimal fallback model list'
        }

def test_connection() -> Dict[str, Any]:
    """
    Test the connection to the main application.

    Returns:
        dict: Connection test result:
            {
                'success': bool,
                'latency': float,   # Response time in seconds
                'main_app_status': str,
                'error': str        # Error message (if failed)
            }
    """

    start_time = time.time()

    try:
        response = requests.get(
            f"{MAIN_APP_URL}/agent_development_assessment/api/health",
            timeout=10
        )

        latency = time.time() - start_time

        if response.status_code == 200:
            return {
                'success': True,
                'latency': round(latency, 3),
                'main_app_status': 'healthy',
                'main_app_url': MAIN_APP_URL
            }
        else:
            return {
                'success': False,
                'latency': round(latency, 3),
                'error': f'HTTP {response.status_code}',
                'main_app_url': MAIN_APP_URL
            }

    except Exception as e:
        return {
            'success': False,
            'latency': time.time() - start_time,
            'error': str(e),
            'main_app_url': MAIN_APP_URL
        }

# Module-level initialization and testing
if __name__ == "__main__":
    # Test the connection when module is run directly
    print("Testing LLM client connection...")

    connection_test = test_connection()
    if connection_test['success']:
        print(f"✓ Connection successful (latency: {connection_test['latency']}s)")

        # Test a simple LLM call
        print("Testing LLM call...")
        test_response = make_llm_call(
            system_prompt="You are a helpful assistant.",
            user_prompt="Say 'Hello from the container!'"
        )

        if test_response['success']:
            print(f"✓ LLM call successful: {test_response['response']}")
        else:
            print(f"✗ LLM call failed: {test_response['error']}")

    else:
        print(f"✗ Connection failed: {connection_test['error']}")
        print(f"Main app URL: {MAIN_APP_URL}")
        print("Make sure the main application is running and accessible.")