"""
Flask Application for IoT Coffee Machine Agent Container
This file is READ-ONLY and cannot be modified by candidates.
It provides the main test execution endpoint for the evaluation system.
"""

from flask import Flask, request, jsonify
import sys
import os
import json
import traceback
import logging
from pathlib import Path
from typing import Dict, Any
import importlib.util

# Configure logging to both stdout and file
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('/home/ubuntu/agent_app/container_app.log')
    ]
)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)
app.config['JSON_SORT_KEYS'] = False

# Add current directory to path for imports
sys.path.insert(0, '/home/ubuntu/agent_app')

logger.info("Container Flask app initialized")

def load_agent_module():
    """Dynamically load the agent module from agent.py"""
    try:
        agent_path = Path('/home/ubuntu/agent_app/agent.py')
        if not agent_path.exists():
            return None, "agent.py file not found"

        # Clear cached module to force reload of latest code
        if "agent" in sys.modules:
            del sys.modules["agent"]

        # Also clear any submodules that might have been imported
        modules_to_remove = [key for key in sys.modules.keys() if key.startswith("agent.")]
        for module_name in modules_to_remove:
            del sys.modules[module_name]

        spec = importlib.util.spec_from_file_location("agent", agent_path)
        agent_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(agent_module)

        # Support both patterns: module-level process_query or create_agent factory
        if not (hasattr(agent_module, 'process_query') or hasattr(agent_module, 'create_agent')):
            return None, "Neither process_query function nor create_agent function found in agent.py"

        return agent_module, None
    except Exception as e:
        return None, f"Error loading agent module: {str(e)}"

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'iot-coffee-machine-container',
        'version': '1.0.0'
    })

@app.route('/api/test', methods=['POST'])
def run_test():
    """
    Main test execution endpoint.
    Receives test input and returns agent response.
    """
    try:
        # Clear LLM call history at start of test
        import llm_client
        llm_client.clear_llm_calls()

        # Get test input
        data = request.get_json()
        if not data:
            return jsonify({
                'success': False,
                'error': 'No JSON data provided'
            }), 400

        test_input = data.get('input', '')
        test_type = data.get('test_type', 'general')
        test_id = data.get('test_id', 'unknown')
        test_case_id = data.get('test_case_id')  # Unique test case execution ID
        batch_id = data.get('batch_id')  # Optional batch ID for batch runs
        is_submission = data.get('is_submission', False)  # True for submission tests (bypasses quota)

        # Set test context for this test execution
        # This allows make_llm_call() to automatically include test_id/test_case_id/batch_id/is_submission
        llm_client.set_test_context(test_id=test_id, test_case_id=test_case_id, batch_id=batch_id, is_submission=is_submission)

        # Load agent module
        agent_module, error = load_agent_module()
        if error:
            logger.error(f"Failed to load agent module for test {test_id}: {error}")
            return jsonify({
                'success': False,
                'error': error,
                'test_id': test_id
            }), 500

        logger.info(f"Running test {test_id}: {test_input[:100]}...")

        # Execute test
        try:
            # Support both patterns: module-level process_query or class-based agent
            if hasattr(agent_module, 'process_query'):
                # Module-level process_query function (master solutions pattern)
                result = agent_module.process_query(test_input)

                # Handle dict response with 'response' and 'metadata' keys
                if isinstance(result, dict):
                    response_text = result.get('response', str(result))
                    metadata = result.get('metadata', {})
                else:
                    response_text = str(result)
                    metadata = {}

            elif hasattr(agent_module, 'create_agent'):
                # Class-based agent with create_agent factory
                agent = agent_module.create_agent()
                if agent is None:
                    return jsonify({
                        'success': False,
                        'error': 'create_agent returned None',
                        'test_id': test_id
                    }), 500

                # Prepare context for agent
                context = {
                    'test_type': test_type,
                    'test_id': test_id
                }

                # Call the agent's process_query method
                response = agent.process_query(test_input, context)

                # Ensure response is a string
                if isinstance(response, str):
                    response_text = response
                    metadata = {}
                elif isinstance(response, dict):
                    response_text = response.get('response', str(response))
                    metadata = response.get('metadata', {})
                else:
                    response_text = str(response)
                    metadata = {}
            else:
                return jsonify({
                    'success': False,
                    'error': 'No supported agent pattern found',
                    'test_id': test_id
                }), 500

            # Get LLM call history for this test
            llm_calls = llm_client.get_llm_calls()

            # Add LLM calls to metadata
            if 'llm_calls' not in metadata:
                metadata['llm_calls'] = llm_calls

            logger.info(f"Test {test_id} completed successfully")
            return jsonify({
                'success': True,
                'response': response_text,
                'metadata': metadata,
                'test_id': test_id
            })

        except Exception as e:
            error_traceback = traceback.format_exc()
            logger.error(f"❌ ERROR in test {test_id}: {str(e)}")
            logger.error(f"Full traceback:\n{error_traceback}")
            return jsonify({
                'success': False,
                'error': f'Error executing agent: {str(e)}',
                'test_id': test_id,
                'traceback': error_traceback
            }), 500

    except Exception as e:
        error_traceback = traceback.format_exc()
        logger.error(f"❌ UNEXPECTED ERROR: {str(e)}")
        logger.error(f"Full traceback:\n{error_traceback}")
        return jsonify({
            'success': False,
            'error': f'Unexpected error: {str(e)}',
            'traceback': error_traceback
        }), 500

@app.route('/api/validate', methods=['GET'])
def validate_setup():
    """Validate that the agent setup is correct"""
    checks = {
        'agent_file_exists': False,
        'create_agent_exists': False,
        'llm_client_exists': False,
        'requirements_exists': False,
        'resources_accessible': False,
        'workspace_writable': False
    }

    # Check agent.py exists
    agent_path = Path('/home/ubuntu/agent_app/agent.py')
    checks['agent_file_exists'] = agent_path.exists()

    # Check process_query or create_agent function
    if checks['agent_file_exists']:
        agent_module, error = load_agent_module()
        checks['create_agent_exists'] = (agent_module is not None and
                                         (hasattr(agent_module, 'process_query') or
                                          hasattr(agent_module, 'create_agent')))

    # Check llm_client.py exists
    llm_client_path = Path('/home/ubuntu/agent_app/llm_client.py')
    checks['llm_client_exists'] = llm_client_path.exists()

    # Check requirements.txt exists
    requirements_path = Path('/home/ubuntu/agent_app/requirements.txt')
    checks['requirements_exists'] = requirements_path.exists()

    # Check resources directory
    resources_path = Path('/home/ubuntu/agent_app/resources')
    checks['resources_accessible'] = resources_path.exists() and resources_path.is_dir()

    # Check workspace directory
    workspace_path = Path('/home/ubuntu/agent_app/workspace')
    checks['workspace_writable'] = workspace_path.exists() and os.access(workspace_path, os.W_OK)


    all_valid = all(checks.values())

    return jsonify({
        'valid': all_valid,
        'checks': checks
    }), 200 if all_valid else 400

@app.route('/api/info', methods=['GET'])
def get_info():
    """Get information about the container environment"""
    return jsonify({
        'environment': {
            'python_version': sys.version,
            'working_directory': os.getcwd(),
            'user': os.environ.get('USER', 'unknown'),
            'home': os.environ.get('HOME', '/app')
        },
        'paths': {
            'agent': '/home/ubuntu/agent_app/agent.py',
            'llm_client': '/home/ubuntu/agent_app/llm_client.py',
            'requirements': '/home/ubuntu/agent_app/requirements.txt',
            'resources': '/home/ubuntu/agent_app/resources',
            'workspace': '/home/ubuntu/agent_app/workspace'
        },
        'permissions': {
            'agent_writable': os.access('/home/ubuntu/agent_app/agent.py', os.W_OK),
            'workspace_writable': os.access('/home/ubuntu/agent_app/workspace', os.W_OK),
            'resources_readonly': not os.access('/home/ubuntu/agent_app/resources', os.W_OK),
            'app_readonly': not os.access('/home/ubuntu/agent_app/app.py', os.W_OK),
            'llm_client_readonly': not os.access('/home/ubuntu/agent_app/llm_client.py', os.W_OK),
            'requirements_readonly': not os.access('/home/ubuntu/agent_app/requirements.txt', os.W_OK)
        }
    })

@app.route('/api/status', methods=['GET'])
def get_status():
    """Get current status of the agent service"""
    agent_module, error = load_agent_module()

    # Get LLM client configuration
    import llm_client
    llm_config = {
        'MAIN_APP_URL': llm_client.MAIN_APP_URL,
        'LLM_ENDPOINT': llm_client.LLM_ENDPOINT,
        'EVALUATION_ID': os.environ.get('EVALUATION_ID', 'not_set'),
        'HOSTNAME': os.environ.get('HOSTNAME', 'not_set')
    }

    return jsonify({
        'status': 'running',
        'agent_loaded': agent_module is not None,
        'agent_error': error,
        'service': 'iot-coffee-machine-container',
        'version': '1.0.0',
        'llm_config': llm_config
    })

@app.route('/api/query', methods=['POST'])
def query_agent():
    """Alternative endpoint for querying the agent (alias for /api/test)"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({
                'success': False,
                'error': 'No JSON data provided'
            }), 400

        # Extract query from either 'query', 'message', or 'input' field
        query = data.get('query') or data.get('message') or data.get('input', '')
        if not query:
            return jsonify({
                'success': False,
                'error': 'No query provided'
            }), 400

        # Forward to the main test endpoint
        test_data = {
            'input': query,
            'test_type': data.get('test_type', 'query'),
            'test_id': data.get('test_id', 'query_test')
        }

        # Use the same logic as run_test
        request._cached_json = test_data
        return run_test()

    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Query error: {str(e)}',
            'traceback': traceback.format_exc()
        }), 500

@app.route('/', methods=['GET'])
def root():
    """Root endpoint with basic service information"""
    return jsonify({
        'service': 'iot-coffee-machine-container',
        'version': '1.0.0',
        'status': 'running',
        'endpoints': [
            '/health',
            '/api/test',
            '/api/query',
            '/api/validate',
            '/api/info',
            '/api/status'
        ]
    })

if __name__ == '__main__':
    # Run Flask app
    # In production container, this will be run by gunicorn
    app.run(host='0.0.0.0', port=5000, debug=False)