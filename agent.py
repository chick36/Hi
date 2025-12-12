"""
IoT Coffee Machine Agent

Implement your agent logic to handle queries about the coffee machine.
Resources are available in the /resources directory.
"""

import os
import pandas as pd
import numpy as np
from typing import Dict, Any
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_llm_client import CustomChatModel
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import HumanMessage, SystemMessage
import logging

# Configure logging
logger = logging.getLogger(__name__)

# ==================================================================================
# CACHE CONFIGURATION
# ==================================================================================
# IMPORTANT: This prevents permission errors when libraries try to cache in /root/.cache
# which the ubuntu user cannot access. Uncomment these lines if you're using:
# - HuggingFace embeddings (sentence-transformers)
# - ChromaDB vector store
# - Any ML models that download/cache files

if os.path.exists("/home/ubuntu"):
    cache_dir = "/home/ubuntu/.cache/chromadb"
    home_dir = "/home/ubuntu"
else:
    cache_dir = "/tmp/chromadb_agent_cache"  # Fallback for local testing
    home_dir = os.path.expanduser("~")

os.makedirs(cache_dir, exist_ok=True)

# Set cache environment variables BEFORE importing libraries
os.environ['HF_HOME'] = cache_dir
os.environ['SENTENCE_TRANSFORMERS_HOME'] = cache_dir
os.environ['TRANSFORMERS_CACHE'] = cache_dir
os.environ['TORCH_HOME'] = cache_dir
os.environ['XDG_CACHE_HOME'] = cache_dir
os.environ['HUGGINGFACE_HUB_CACHE'] = cache_dir
os.environ['HOME'] = home_dir
# ==================================================================================

import chromadb
from chromadb.utils import embedding_functions

class CoffeeMachineAgent:
    """Main agent class for handling IoT Coffee Machine queries"""

    def __init__(self):
        """Initialize agent with resources"""
        # TODO: Initialize your agent here

        # Initialize ChromaDB
        self._initialize_chromadb()

    def _initialize_chromadb(self):
        """Initialize ChromaDB client, embeddings, and collection"""
        try:
            logger.info(f"Initializing ChromaDB with cache dir: {cache_dir}")

            # Use EphemeralClient (in-memory) to avoid any file system issues
            self.chroma_client = chromadb.EphemeralClient()
            logger.info("ChromaDB client created")

            self.embedding_function = embedding_functions.DefaultEmbeddingFunction()
            logger.info("Embedding function created")

            # Use get_or_create to handle both new and existing collections
            self.collection = self.chroma_client.get_or_create_collection(
                name="coffee_machine_collection",
                embedding_function=self.embedding_function
            )
            logger.info("ChromaDB collection ready (get_or_create)")

            logger.info("ChromaDB initialized successfully (in-memory, no cache issues)")
        except Exception as e:
            import traceback
            logger.error(f"ChromaDB initialization error: {e}")
            logger.error(f"Full traceback: {traceback.format_exc()}")
            self.chroma_client = None
            self.collection = None

    def process_query(self, query: str) -> Dict[str, Any]:
        """
        Process user queries about the coffee machine.

        Args:
            query: User query string

        Returns:
            dict: Response dictionary with 'response' and 'metadata' keys
                  Example: {'response': 'answer text', 'metadata': {}}
        """
        # TODO: Implement your agent logic here

        return {
            'response': f"I received your query: {query}",
            'metadata': {}
        }

############################################
# Do not modify the code below this line
############################################
# Global agent instance
_agent = None


def get_agent() -> CoffeeMachineAgent:
    """Get or create the global agent instance"""
    global _agent
    if _agent is None:
        _agent = CoffeeMachineAgent()
    return _agent


def process_query(query: str) -> Dict[str, Any]:
    """
    Main entry point for query processing.
    This function is called by the test harness.

    Args:
        query: User query string

    Returns:
        Response dictionary with 'response' and 'metadata' keys
    """
    agent = get_agent()
    return agent.process_query(query)
