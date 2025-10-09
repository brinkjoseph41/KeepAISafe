import os
import time
import logging
from typing import List, Dict, Any, Optional, Tuple
from pinecone import Pinecone, ServerlessSpec
from config import (
    PINECONE_API_KEY, PINECONE_INDEX_NAME, EMBEDDING_DIMENSIONS, SIMILARITY_THRESHOLD
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class PineconeService:
    """Service for managing Pinecone vector database operations"""
    
    def __init__(self):
        self.pc = Pinecone(api_key=PINECONE_API_KEY)
        self.index_name = PINECONE_INDEX_NAME
        self.namespace = "ai_incident_articles"
        self.index = None
        self._ensure_index_exists()
    
    def _ensure_index_exists(self):
        """Create Pinecone index if it doesn't exist"""
        try:
            # Check if index exists
            existing_indexes = [index.name for index in self.pc.list_indexes()]
            
            if self.index_name not in existing_indexes:
                logger.info(f"Creating Pinecone index: {self.index_name}")
                
                self.pc.create_index(
                    name=self.index_name,
                    dimension=EMBEDDING_DIMENSIONS,
                    metric='cosine',
                    spec=ServerlessSpec(
                        cloud='aws',
                        region='us-east-1'
                    )
                )
                
                # Wait for index to be ready
                while not self.pc.describe_index(self.index_name).status['ready']:
                    logger.info("Waiting for index to be ready...")
                    time.sleep(5)
                
                logger.info(f"Index {self.index_name} created successfully")
            else:
                logger.info(f"Index {self.index_name} already exists")
            
            # Connect to the index
            self.index = self.pc.Index(self.index_name)
            
        except Exception as e:
            logger.error(f"Error setting up Pinecone index: {str(e)}")
            raise
    
    def search_similar_articles(self, embedding: List[float], top_k: int = 1) -> List[Dict[str, Any]]:
        """Search for similar articles in Pinecone"""
        try:
            query_response = self.index.query(
                vector=embedding,
                top_k=top_k,
                namespace=self.namespace,
                include_metadata=True,
                include_values=False
            )
            
            return [{
                'id': match.id,
                'similarity_score': float(match.score),
                'metadata': match.metadata
            } for match in query_response.matches]
            
        except Exception as e:
            logger.error(f"Error searching: {str(e)}")
            return []
    
    def is_duplicate(self, embedding: List[float]) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Check if article is duplicate by finding similar embeddings.
        
        HOW IT WORKS:
        1. Searches Pinecone for the most similar article (cosine similarity)
        2. If similarity >= 0.85 (85%), considers it a duplicate
        3. Embeddings are NEVER exactly the same (similarity = 1.0) because:
           - Different articles about same incident have slightly different wording
           - OpenAI embeddings capture semantic meaning, not exact text matches
           - Even identical text might have tiny floating-point differences
        
        SIMILARITY SCORES:
        - 0.95-1.0: Very likely same incident, different articles
        - 0.85-0.95: Likely same incident, more variation in content  
        - 0.70-0.85: Similar topic but probably different incidents
        - <0.70: Different incidents
        """
        similar_articles = self.search_similar_articles(embedding, top_k=1)
        
        if not similar_articles:
            return False, None
        
        most_similar = similar_articles[0]
        
        # Log similarity score for debugging
        logger.info(f"Most similar article has similarity: {most_similar['similarity_score']:.3f}")
        
        if most_similar['similarity_score'] >= SIMILARITY_THRESHOLD:
            return True, most_similar
        
        return False, most_similar
    
    def upsert_articles_batch(self, articles_with_embeddings: List[Dict[str, Any]]):
        """Insert articles to Pinecone"""
        vectors = []
        for article in articles_with_embeddings:
            vectors.append({
                'id': str(article['id']),
                'values': article['embedding'],
                'metadata': article['metadata']
            })
        
        if vectors:
            self.index.upsert(vectors=vectors, namespace=self.namespace)
