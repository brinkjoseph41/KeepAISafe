#!/usr/bin/env python3
"""
Simple AI Article Deduplication Engine
Load articles -> Generate embeddings -> Check Pinecone -> Insert unique articles
"""

import logging
from deduplication_processor import DeduplicationProcessor

# Simple logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

def main():
    """Process all articles in batches"""
    try:
        processor = DeduplicationProcessor()
        
        # Keep processing batches until no more articles
        batch_count = 0
        while True:
            batch_count += 1
            logger.info(f"Starting batch {batch_count}")
            
            # Process one batch
            articles_processed = processor.process_batch()
            
            # If no articles were processed, we're done
            if not articles_processed:
                logger.info("All articles processed!")
                break
                
    except Exception as e:
        logger.error(f"Error: {str(e)}")

if __name__ == "__main__":
    main()