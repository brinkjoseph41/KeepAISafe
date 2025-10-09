import os
import psycopg2
from psycopg2.extras import RealDictCursor, execute_values
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DatabaseService:
    """Service for database operations related to deduplication"""
    
    def __init__(self):
        self.db_config = {
            'dbname': os.getenv("DB_NAME", "defaultdb"),
            'user': os.getenv("DB_USER", "avnadmin"),
            'password': os.getenv("DB_PASSWORD"),
            'host': os.getenv("DB_HOST"),
            'port': int(os.getenv("DB_PORT", "5432")),
            'sslmode': os.getenv("DB_SSLMODE", "require")
        }
    
    def get_connection(self):
        """Get database connection"""
        return psycopg2.connect(**self.db_config)
    
    def load_unprocessed_articles(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Load articles that haven't been processed yet"""
        try:
            conn = self.get_connection()
            cur = conn.cursor(cursor_factory=RealDictCursor)
            
            # First ensure the processed column exists
            cur.execute("""
                ALTER TABLE articles 
                ADD COLUMN IF NOT EXISTS dedup_processed BOOLEAN DEFAULT FALSE
            """)
            
            # Load unprocessed articles
            query = """
                SELECT id, title, link, description, content, pubDate as date, country, category
                FROM articles
                WHERE category IS NOT NULL 
                AND category != '' 
                AND category != 'N/A'
                AND (title IS NOT NULL OR description IS NOT NULL OR content IS NOT NULL)
                AND (dedup_processed IS NULL OR dedup_processed = FALSE)
                ORDER BY id ASC
                LIMIT %s
            """
            
            cur.execute(query, (limit,))
            articles = cur.fetchall()
            
            conn.commit()
            cur.close()
            conn.close()
            
            return [dict(article) for article in articles]
            
        except Exception as e:
            logger.error(f"Error loading articles: {str(e)}")
            return []
    
    def mark_articles_processed(self, article_ids: List[int]):
        """Mark articles as processed"""
        if not article_ids:
            return
            
        try:
            conn = self.get_connection()
            cur = conn.cursor()
            
            # Mark articles as processed
            cur.execute("""
                UPDATE articles 
                SET dedup_processed = TRUE 
                WHERE id = ANY(%s)
            """, (article_ids,))
            
            conn.commit()
            cur.close()
            conn.close()
            
        except Exception as e:
            logger.error(f"Error marking articles processed: {str(e)}")
