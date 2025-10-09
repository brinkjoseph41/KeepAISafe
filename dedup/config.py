# Deduplication Configuration
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Required API keys
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Core settings with sensible defaults
BATCH_SIZE = 50
SIMILARITY_THRESHOLD = 0.85
EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIMENSIONS = 1536
PINECONE_INDEX_NAME = "ai-incident-dedup"
