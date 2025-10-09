import os
import time
import logging
from typing import List, Dict, Any, Optional
from openai import OpenAI
import numpy as np
from config import (
    OPENAI_API_KEY, EMBEDDING_MODEL, EMBEDDING_DIMENSIONS
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class EmbeddingService:
    """Service for generating embeddings using OpenAI's embedding API"""
    
    def __init__(self):
        self.client = OpenAI(api_key=OPENAI_API_KEY)
        self.model = EMBEDDING_MODEL
        self.dimensions = EMBEDDING_DIMENSIONS
    
    def preprocess_text(self, article: Dict[str, Any]) -> str:
        """
        Preprocess article text for embedding generation.
        Combines title, description, and content with appropriate weights.
        """
        title = article.get('title', '').strip()
        description = article.get('description', '').strip()
        content = article.get('content', '').strip()
        
        # Create weighted text representation
        # Title is most important for deduplication, then description, then content
        weighted_text_parts = []
        
        if title:
            # Title gets highest weight (repeated 3 times)
            weighted_text_parts.extend([title] * 3)
        
        if description:
            # Description gets medium weight (repeated 2 times)
            weighted_text_parts.extend([description] * 2)
        
        if content:
            # Content gets normal weight (once)
            # Truncate content if too long to focus on beginning
            truncated_content = content[:4000] if len(content) > 4000 else content
            weighted_text_parts.append(truncated_content)
        
        # Combine all parts
        combined_text = ' '.join(weighted_text_parts)
        
        # Final truncation to stay within limits
        if len(combined_text) > 8000:
            combined_text = combined_text[:8000]
        
        return combined_text
    
    def generate_embedding(self, text: str) -> Optional[List[float]]:
        """Generate embedding using OpenAI API"""
        if not text or len(text.strip()) < 50:
            return None
        
        try:
            response = self.client.embeddings.create(
                model=self.model,
                input=text.strip(),
                dimensions=self.dimensions
            )
            return response.data[0].embedding
        except Exception:
            return None
    
    def generate_embeddings_batch(self, articles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Generate embeddings for articles"""
        results = []
        
        for article in articles:
            text = self.preprocess_text(article)
            if not text or len(text.strip()) < 50:
                continue
            
            embedding = self.generate_embedding(text)
            if embedding is not None:
                article_with_embedding = article.copy()
                article_with_embedding['embedding'] = embedding
                results.append(article_with_embedding)
            
            time.sleep(0.1)
        
        return results
    
    def get_text_metadata(self, article: Dict[str, Any]) -> Dict[str, Any]:
        """Extract metadata for Pinecone"""
        return {
            'article_id': str(article.get('id', '')),
            'title': article.get('title', '')[:200],
            'url': article.get('url', '')[:200] if article.get('url') else article.get('link', '')[:200],
            'category': article.get('category', ''),
            'date': str(article.get('date', '')) if article.get('date') else str(article.get('pubDate', '')),
            'country': str(article.get('country', []))
        }
