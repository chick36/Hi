"""
LangChain-Compatible LLM Client for Container
This module provides a BaseChatModel implementation that integrates with LangChain's
chaining system, ChatPromptTemplate, and LCEL while using a validated LLM endpoint.

This file is READ-ONLY and provides secure LLM access with LangChain compatibility.
"""

import logging
from typing import Any, List, Optional, Iterator, Dict
from pydantic import Field

# LangChain imports
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    BaseMessage,
    AIMessage,
    HumanMessage,
    SystemMessage,
    ChatMessage,
    FunctionMessage,
    ToolMessage
)
from langchain_core.outputs import ChatResult, ChatGeneration, LLMResult
from langchain_core.callbacks.manager import (
    CallbackManagerForLLMRun,
    AsyncCallbackManagerForLLMRun
)
from langchain_core.runnables import RunnableConfig

# Import existing llm_client for actual LLM calls
import llm_client

# Configure logging
logger = logging.getLogger(__name__)


class CustomChatModel(BaseChatModel):
    """
    LangChain-compatible chat model using a validated LLM endpoint.

    This model integrates with LangChain's ecosystem including:
    - ChatPromptTemplate
    - Chains (LCEL)
    - Agents
    - RunnableSequence

    Features:
    - Validates prompts through security layer
    - Tracks LLM usage and costs
    - Maintains test context for evaluation
    - Full compatibility with LangChain message types

    Example:
        >>> from langchain_core.prompts import ChatPromptTemplate
        >>> from langchain_llm_client import CustomChatModel
        >>>
        >>> llm = CustomChatModel()
        >>> prompt = ChatPromptTemplate.from_messages([
        ...     ("system", "You are a helpful assistant."),
        ...     ("human", "{question}")
        ... ])
        >>> chain = prompt | llm
        >>> response = chain.invoke({"question": "Hello!"})
        >>> print(response.content)
    """

    model_name: str = Field(
        default="custom-llm",
        description="Model identifier for custom LLM system"
    )

    test_id: Optional[str] = Field(
        default=None,
        description="Test case ID (for test executions)"
    )

    batch_id: Optional[str] = Field(
        default=None,
        description="Batch ID (for batch test runs)"
    )

    temperature: float = Field(
        default=0.7,
        description="Temperature parameter (passed to underlying model)"
    )

    max_tokens: Optional[int] = Field(
        default=None,
        description="Maximum tokens to generate"
    )

    class Config:
        """Pydantic configuration"""
        arbitrary_types_allowed = True

    @property
    def _llm_type(self) -> str:
        """Return identifier for this LLM type."""
        return "custom-chat"

    @property
    def _identifying_params(self) -> Dict[str, Any]:
        """Return identifying parameters for this model."""
        return {
            "model_name": self.model_name,
            "test_id": self.test_id,
            "batch_id": self.batch_id
        }

    def _convert_messages_to_prompts(self, messages: List[BaseMessage]) -> tuple[str, str]:
        """
        Convert LangChain messages to system_prompt and user_prompt format.

        Args:
            messages: List of LangChain message objects

        Returns:
            tuple: (system_prompt, user_prompt)
        """
        system_messages = []
        user_messages = []

        for message in messages:
            if isinstance(message, SystemMessage):
                system_messages.append(message.content)
            elif isinstance(message, HumanMessage):
                user_messages.append(message.content)
            elif isinstance(message, AIMessage):
                # Include AI messages as context in user prompt
                user_messages.append(f"Assistant: {message.content}")
            elif isinstance(message, (FunctionMessage, ToolMessage)):
                # Include function/tool outputs as context
                user_messages.append(f"Tool result: {message.content}")
            elif isinstance(message, ChatMessage):
                # Generic chat message - add to user messages with role prefix
                user_messages.append(f"{message.role}: {message.content}")

        # Combine system messages
        system_prompt = "\n".join(system_messages) if system_messages else "You are a helpful assistant."

        # Combine user messages
        user_prompt = "\n".join(user_messages) if user_messages else ""

        if not user_prompt:
            raise ValueError("No user message found in conversation. At least one HumanMessage is required.")

        return system_prompt, user_prompt

    def _create_chat_result(self, llm_response: Dict[str, Any]) -> ChatResult:
        """
        Convert llm_client response to LangChain ChatResult format.

        Args:
            llm_response: Response dict from llm_client.make_llm_call()

        Returns:
            ChatResult: LangChain chat result with message and metadata
        """
        if llm_response.get('success'):
            # Extract response text
            response_text = llm_response.get('response', '')

            # Create AI message
            message = AIMessage(content=response_text)

            # Build metadata
            generation_info = {
                'model_used': llm_response.get('model_used', 'unknown'),
                'tokens_used': llm_response.get('tokens_used', 0),
                'token_breakdown': llm_response.get('token_breakdown', {}),
                'cost_estimate': llm_response.get('cost_estimate', 0.0),
                'execution_time': llm_response.get('execution_time', 0.0),
                'call_id': llm_response.get('call_id', ''),
                'validation_passed': llm_response.get('validation_passed', True)
            }

            # Add warning information if present
            if llm_response.get('warning'):
                generation_info['warning'] = llm_response.get('warning')
                generation_info['error_type'] = llm_response.get('error_type', '')
                generation_info['truncated'] = llm_response.get('truncated', False)
                generation_info['max_completion_tokens'] = llm_response.get('max_completion_tokens', 0)

            # Create generation
            generation = ChatGeneration(
                message=message,
                generation_info=generation_info
            )

            # Create result with token usage information
            llm_output = {
                'model_name': llm_response.get('model_used', self.model_name),
                'token_usage': {
                    'total_tokens': llm_response.get('tokens_used', 0),
                    'prompt_tokens': llm_response.get('token_breakdown', {}).get('prompt_tokens', 0),
                    'completion_tokens': llm_response.get('token_breakdown', {}).get('completion_tokens', 0)
                }
            }

            return ChatResult(
                generations=[generation],
                llm_output=llm_output
            )

        else:
            # Handle error case
            error_msg = llm_response.get('error', 'Unknown error occurred')

            # Create error message as AI message
            message = AIMessage(
                content=f"[Error: {error_msg}]"
            )

            # Build error metadata
            generation_info = {
                'error': error_msg,
                'validation_error': llm_response.get('validation_error', False),
                'detected_pattern': llm_response.get('detected_pattern', ''),
                'suggestion': llm_response.get('suggestion', ''),
                'execution_time': llm_response.get('execution_time', 0.0)
            }

            generation = ChatGeneration(
                message=message,
                generation_info=generation_info
            )

            return ChatResult(generations=[generation])

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any
    ) -> ChatResult:
        """
        Generate a response using the validated LLM endpoint.

        This is the main method called by LangChain when generating responses.

        Args:
            messages: List of conversation messages
            stop: List of stop sequences (not currently supported)
            run_manager: Callback manager for tracking
            **kwargs: Additional arguments

        Returns:
            ChatResult: Generated response with metadata
        """
        # Convert messages to prompt format
        try:
            system_prompt, user_prompt = self._convert_messages_to_prompts(messages)
        except ValueError as e:
            logger.error(f"Message conversion error: {e}")
            # Return error result
            error_message = AIMessage(content=f"[Error: {str(e)}]")
            generation = ChatGeneration(
                message=error_message,
                generation_info={'error': str(e)}
            )
            return ChatResult(generations=[generation])

        # Log the prompts for debugging
        logger.debug(f"System prompt: {system_prompt[:100]}...")
        logger.debug(f"User prompt: {user_prompt[:100]}...")

        # Make LLM call using existing client
        llm_response = llm_client.make_llm_call(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            test_id=self.test_id,
            batch_id=self.batch_id
        )

        # Convert to ChatResult
        result = self._create_chat_result(llm_response)

        # Log success/failure
        if llm_response.get('success'):
            logger.info(f"LLM generation successful. Tokens: {llm_response.get('tokens_used', 0)}")
        else:
            logger.warning(f"LLM generation failed: {llm_response.get('error', 'Unknown error')}")

        return result

    async def _agenerate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[AsyncCallbackManagerForLLMRun] = None,
        **kwargs: Any
    ) -> ChatResult:
        """
        Async generation (currently just calls sync version).

        Future enhancement: Implement true async support.
        """
        # For now, fall back to sync implementation
        # In the future, this could use asyncio with the llm_client
        return self._generate(messages, stop, None, **kwargs)

    def _stream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any
    ) -> Iterator[ChatGeneration]:
        """
        Stream generation (not currently supported).

        Falls back to non-streaming generation.
        """
        # Not implemented - fall back to regular generation
        result = self._generate(messages, stop, run_manager, **kwargs)
        yield result.generations[0]

    @property
    def _default_params(self) -> Dict[str, Any]:
        """Get default parameters for this model."""
        return {
            "temperature": self.temperature,
            "max_tokens": self.max_tokens
        }


# Convenience function for quick usage
def create_llm(
    test_id: Optional[str] = None,
    batch_id: Optional[str] = None,
    **kwargs
) -> CustomChatModel:
    """
    Create a CustomChatModel instance.

    Args:
        test_id: Test case ID (for test executions)
        batch_id: Batch ID (for batch test runs)
        **kwargs: Additional parameters for the model

    Returns:
        CustomChatModel: Configured LangChain-compatible chat model

    Example:
        >>> llm = create_llm()
        >>> response = llm.invoke([HumanMessage(content="Hello!")])
        >>> print(response.content)
    """
    return CustomChatModel(
        test_id=test_id,
        batch_id=batch_id,
        **kwargs
    )


# Module-level testing
if __name__ == "__main__":
    print("Testing CustomChatModel...")

    # Test basic usage
    llm = CustomChatModel()

    # Test with simple message
    messages = [
        SystemMessage(content="You are a helpful assistant."),
        HumanMessage(content="Say 'Hello from LangChain integration!'")
    ]

    result = llm.invoke(messages)
    print(f"Response: {result.content}")

    # Test with ChatPromptTemplate
    try:
        from langchain_core.prompts import ChatPromptTemplate

        prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a helpful assistant."),
            ("human", "{question}")
        ])

        chain = prompt | llm
        response = chain.invoke({"question": "What is 2+2?"})
        print(f"Chain response: {response.content}")

    except Exception as e:
        print(f"Chain test failed: {e}")
