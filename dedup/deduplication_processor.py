import logging
from typing import List, Dict, Any
from embedding_service import EmbeddingService
from pinecone_service import PineconeService
from database_service import DatabaseService

logger = logging.getLogger(__name__)

class DeduplicationProcessor:
    """Main processor for article deduplication workflow"""
    
    def __init__(self):
        self.embedding_service = EmbeddingService()
        self.pinecone_service = PineconeService()
        self.database_service = DatabaseService()
    
    def process_batch(self) -> bool:
        """Process a batch of articles. Returns True if articles were processed."""
        
        # Load unprocessed articles
        articles = self.database_service.load_unprocessed_articles(50)
        if not articles:
            logger.info("No unprocessed articles found")
            return False
        
        logger.info(f"Processing {len(articles)} unprocessed articles")
        
        # Generate embeddings
        articles_with_embeddings = self.embedding_service.generate_embeddings_batch(articles)
        if not articles_with_embeddings:
            # Mark as processed even if no embeddings (so we don't retry forever)
            article_ids = [a['id'] for a in articles]
            self.database_service.mark_articles_processed(article_ids)
            return True
        
        # Check for duplicates and collect unique articles
        unique_articles = []
        duplicate_count = 0
        for article in articles_with_embeddings:
            result = self._process_single_article(article)
            if not result['is_duplicate']:
                unique_articles.append(result)
            else:
                duplicate_count += 1
        
        # Insert unique articles to Pinecone
        if unique_articles:
            logger.info(f"Inserting {len(unique_articles)} unique articles to Pinecone")
            self._upsert_to_pinecone(unique_articles)
        
        if duplicate_count > 0:
            logger.info(f"Skipped {duplicate_count} duplicate articles")
        
        # Mark all articles as processed
        all_article_ids = [a['id'] for a in articles_with_embeddings]
        self.database_service.mark_articles_processed(all_article_ids)
        
        return True
    
    def _process_single_article(self, article: Dict[str, Any]) -> Dict[str, Any]:
        """Check if article is duplicate"""
        embedding = article['embedding']
        is_duplicate, _ = self.pinecone_service.is_duplicate(embedding)
        
        return {
            'article': article,
            'is_duplicate': is_duplicate,
            'embedding': embedding
        }
    
    
    def _upsert_to_pinecone(self, unique_results: List[Dict[str, Any]]):
        """Insert unique articles to Pinecone"""
        articles_for_upsert = []
        
        for result in unique_results:
            article = result['article']
            embedding = result['embedding']
            metadata = self.embedding_service.get_text_metadata(article)
            
            articles_for_upsert.append({
                'id': article['id'],
                'embedding': embedding,
                'metadata': metadata
            })
        
        self.pinecone_service.upsert_articles_batch(articles_for_upsert)
