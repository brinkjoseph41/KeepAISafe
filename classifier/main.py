import psycopg2
import time
import json
from typing import List, Optional, Dict, Any
from openai import OpenAI
from psycopg2.extras import execute_values
import os
import sys
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()
# Add the project root to Python path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
from classifier.config import (
    BATCH_SIZE, MAX_RETRIES, RATE_LIMIT_DELAY, MODEL_NAME,
    MAX_TOKENS, TEMPERATURE, DB_FETCH_LIMIT, MAX_CONTENT_LENGTH,
    VALID_CATEGORIES
)

# Initialize OpenAI client with API key from environment variables
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def advanced_prefilter(article) -> bool:
    """
    ULTRA-STRICT pre-filter to minimize false positives while ensuring ZERO false negatives.
    Only passes articles with clear AI involvement AND clear incidents/harm.
    """
    if not article:
        return False
    
    try:
        # Extract content
        title = article.get('title', '').strip()
        description = article.get('description', '').strip() 
        content = article.get('content', '').strip()
    except Exception as e:
        return False
    
    # Skip only completely empty articles
    if len(title) < 2 and len(description) < 5 and len(content) < 10:
        return False
    
    # Combine all text for analysis
    full_text = f"{title} {description} {content}".lower()
    title_lower = title.lower()
    
    # === LAYER 1: ALREADY CLASSIFIED ===
    # Only include if already properly classified (not N/A or empty)
    existing_category = article.get('category', '')
    if existing_category and existing_category.strip() and existing_category != 'N/A':
        return True
    
    # === LAYER 2: ULTRA-SPECIFIC AI INCIDENT PATTERNS ===
    # These are the most reliable indicators - very specific combinations
    
    # Death-related AI incidents (highest priority)
    death_ai_patterns = [
        r'\b(?:ai|artificial intelligence|robot|autonomous|self-driving|autopilot)\b.*\b(?:death|died|killed|fatal|fatality|deceased|dead)\b',
        r'\b(?:death|died|killed|fatal|fatality|deceased|dead)\b.*\b(?:ai|artificial intelligence|robot|autonomous|self-driving|autopilot)\b',
        r'\b(?:tesla|waymo|uber)\b.*\b(?:autopilot|ai)\b.*\b(?:death|died|killed|fatal|crash)\b',
        r'\b(?:chatbot|ai)\b.*\b(?:suicide|death|killed)\b',
        r'\b(?:facial recognition|ai)\b.*\b(?:wrong|error|false)\b.*\b(?:arrest|death|harm)\b'
    ]
    
    # Serious accident AI incidents
    accident_ai_patterns = [
        r'\b(?:ai|robot|autonomous|self-driving|autopilot)\b.*\b(?:crash|accident|collision|malfunction)\b',
        r'\b(?:crash|accident|collision|malfunction)\b.*\b(?:ai|robot|autonomous|self-driving|autopilot)\b',
        r'\b(?:tesla|waymo)\b.*\b(?:autopilot|ai|autonomous)\b.*\b(?:crash|accident|collision)\b',
        r'\b(?:robotic surgery|medical ai)\b.*\b(?:error|malfunction|accident)\b'
    ]
    
    import re
    has_death_ai_pattern = any(re.search(pattern, full_text, re.IGNORECASE) for pattern in death_ai_patterns)
    has_accident_ai_pattern = any(re.search(pattern, full_text, re.IGNORECASE) for pattern in accident_ai_patterns)
    
    # === LAYER 3: TITLE-BASED HIGH-CONFIDENCE DETECTION ===
    # Titles are usually focused, so these are high confidence
    title_ai_incident_patterns = [
        # AI + incident in title
        (r'\b(?:ai|robot|autonomous|self-driving|autopilot|tesla)\b', r'\b(?:crash|death|killed|accident|malfunction|error|fatal)\b'),
        # Specific company + AI + incident
        (r'\b(?:tesla|waymo|uber)\b', r'\b(?:autopilot|crash|accident|death|killed)\b'),
        # Chatbot incidents
        (r'\b(?:chatbot|ai)\b', r'\b(?:suicide|death|harm|dangerous)\b'),
        # Facial recognition errors
        (r'\b(?:facial recognition)\b', r'\b(?:error|wrong|false|arrest|mistake)\b')
    ]
    
    for ai_pattern, incident_pattern in title_ai_incident_patterns:
        if re.search(ai_pattern, title_lower) and re.search(incident_pattern, title_lower):
            return True
    
    # === LAYER 4: VERY SPECIFIC KEYWORD COMBINATIONS ===
    
    # Only the most specific AI terms
    high_confidence_ai = [
        'artificial intelligence', 'machine learning', 'neural network',
        'computer vision', 'natural language processing', 'autonomous vehicle',
        'self-driving car', 'robotic surgery', 'facial recognition system',
        'autopilot system', 'ai system', 'ai-powered', 'ai-driven'
    ]
    
    # Medium confidence AI (need more context)
    medium_confidence_ai = [
        'robot', 'robotics', 'autonomous', 'self-driving', 'autopilot',
        'chatbot', 'voice assistant', 'algorithmic'
    ]
    
    # Critical incidents only
    critical_incidents = [
        'death', 'died', 'killed', 'fatal', 'fatality', 'deceased', 'dead',
        'suicide', 'murder', 'homicide'
    ]
    
    # Serious incidents (need more AI context)
    serious_incidents = [
        'crash', 'accident', 'collision', 'malfunction', 'injury', 'injured', 'harm'
    ]
    
    has_high_confidence_ai = any(term in full_text for term in high_confidence_ai)
    has_medium_confidence_ai = any(term in full_text for term in medium_confidence_ai)
    has_critical_incident = any(term in full_text for term in critical_incidents)
    has_serious_incident = any(term in full_text for term in serious_incidents)
    
    # === LAYER 5: ULTRA-STRICT DECISION LOGIC ===
    
    # Tier 1: Pattern-based detection (highest confidence)
    if has_death_ai_pattern or has_accident_ai_pattern:
        return True
    
    # Tier 2: High-confidence AI + any incident
    if has_high_confidence_ai and (has_critical_incident or has_serious_incident):
        return True
    
    # Tier 3: Medium-confidence AI + critical incidents only
    if has_medium_confidence_ai and has_critical_incident:
        return True
    
    # Tier 4: Medium-confidence AI + serious incidents (VERY restrictive)
    if has_medium_confidence_ai and has_serious_incident:
        # Must be in title OR have substantial content with legal/safety context
        if (any(term in title_lower for term in medium_confidence_ai) and 
            any(term in title_lower for term in serious_incidents)):
            return True
        
        # Or must have legal/investigation context
        legal_context = ['lawsuit', 'sued', 'investigation', 'recall', 'banned']
        if any(term in full_text for term in legal_context) and len(full_text) > 500:
            return True
    
    # Tier 5: Specific company + AI context (very targeted)
    ai_companies = ['tesla', 'waymo', 'uber']
    if (any(company in full_text for company in ai_companies) and 
        any(term in full_text for term in ['autopilot', 'autonomous', 'ai', 'self-driving']) and
        (has_critical_incident or has_serious_incident)):
        return True
    
    # Tier 6: Medical/Healthcare AI (very specific)
    medical_ai_terms = ['robotic surgery', 'medical ai', 'ai diagnosis', 'surgical robot']
    medical_incidents = ['misdiagnosis', 'surgical error', 'patient death', 'medical error']
    if (any(term in full_text for term in medical_ai_terms) and 
        (any(term in full_text for term in medical_incidents) or has_critical_incident)):
        return True
    
    # All other cases are filtered out - NO FALLBACKS
    return False

def classify_articles_batch(article) -> List[str]:    
    # Use categories from config
    valid_categories = VALID_CATEGORIES
    
    # Prepare batch content
    articles_text = ""

    system_prompt = f"""
    Below is a blog excerpt and a list of allowed categories.
    Choose exactly one category for the content.
    If the blog is NOT about a death OR accident caused or directly related to AI, then select 'N/A'.
    If you are at all unsure, also select 'N/A'.

    Categories:
    {json.dumps(valid_categories, indent=2)}
    --------------
    Blog Content:
    {article.get("content", "")}
    --------------
    Your task:
    Output only the single correct category for the blog (verbatim) when you can certain, based on the instructions above.
    Other cases, you must return 'N/A'

    """

    for attempt in range(MAX_RETRIES):
        try:
            response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[
                    {"role": "system", "content": system_prompt}
                ],
                max_tokens=MAX_TOKENS,
                temperature=TEMPERATURE
            )
            classification_text = response.choices[0].message.content.strip()
            # Parse JSON response
            print ("######", classification_text)
            if classification_text != 'N/A':
                with open("1.txt", "w") as fp:
                    fp.write(system_prompt)
            return classification_text
            if attempt < MAX_RETRIES - 1:
                time.sleep(RATE_LIMIT_DELAY * (attempt + 1))  # Exponential backoff
                
        except Exception as e:
            print(f"Error on attempt {attempt + 1}: {str(e)}")
            if attempt < MAX_RETRIES - 1:
                time.sleep(RATE_LIMIT_DELAY * (attempt + 1))
    
    # Fallback: return N/A for all articles if all attempts failed
    print("All classification attempts failed, defaulting to 'N/A' for all articles")
    return 'N/A'

def unclassify(article) -> List[str]:    
    # Prepare batch content
    articles_text = ""

    system_prompt = f"""
    {article.get("content", "")}
    --------------
    answer yes if it is artificial intelligence incident(for people)(specific details should be mentioend in the blog-who(only people, not firm or company) where when ,etc) and it only contains single incident of that, not other updates or content
    otherwise no
    no other details needed
    """

    for attempt in range(MAX_RETRIES):
        try:
            response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[
                    {"role": "system", "content": system_prompt}
                ],
                max_tokens=MAX_TOKENS,
                temperature=TEMPERATURE
            )
            classification_text = response.choices[0].message.content.strip()
            return article.get("category", "") + "/" + classification_text.lower()
            if attempt < MAX_RETRIES - 1:
                time.sleep(RATE_LIMIT_DELAY * (attempt + 1))  # Exponential backoff
                
        except Exception as e:
            print(f"Error on attempt {attempt + 1}: {str(e)}")
            if attempt < MAX_RETRIES - 1:
                time.sleep(RATE_LIMIT_DELAY * (attempt + 1))
    
    # Fallback: return N/A for all articles if all attempts failed
    print("All classification attempts failed, defaulting to 'N/A' for all articles")
    return 'N/A'

def classify_articles(articles: List[Dict[str, Any]]) -> List[str]:
    """
    Process articles in batches for efficient classification.
    """
    result = []
    for i in range(0, len(articles)):
        article = articles[i]
        result.append(unclassify(article))
        print (result[-1])
    return result

def get_pg_connection():
    return psycopg2.connect(
        dbname=os.getenv("DB_NAME", "defaultdb"),
        user=os.getenv("DB_USER", "avnadmin"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", "5432")),
        sslmode=os.getenv("DB_SSLMODE", "require")
    )

def save_category_articles(articles, categories):
    conn = get_pg_connection()
    cur = conn.cursor()
    # Batch update all articles in one operation, no need for a for loop

    update_tuples = [(category, article["id"]) for article, category in zip(articles, categories)]
    if update_tuples:
        execute_values(
            cur,
            """
            UPDATE articles AS a SET category = data.category
            FROM (VALUES %s) AS data(category, id)
            WHERE a.id = data.id;
            """,
            update_tuples
        )
    conn.commit()
    cur.close()
    conn.close()

def load_articles():
    articles = []
    conn = get_pg_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, title, url, description, content, date, country, category
        FROM articles
        WHERE category IS NOT NULL AND category != '' AND category != 'N/A' AND NOT (category ~ '.*/(?:yes|no)$')
        LIMIT %s;
    """, (DB_FETCH_LIMIT,))
    rows = cur.fetchall()
    for row in rows:
        articles.append({
            "id": row[0],
            "title": row[1],
            "url": row[2],
            "description": row[3],
            "content": row[4],
            "date": row[5],
            "country": row[6],
            "category": row[7],
        })
    cur.close()
    conn.close()
    return articles

def main():
    """Main processing loop with improved error handling and progress tracking."""
    while True:
        try:
            articles = load_articles()
            if not articles:
                print("No more articles to process. Waiting 30 seconds before checking again...")
                time.sleep(30)
                continue
            
            print(f"Found {len(articles)} articles to classify")
            start_time = time.time()
            
            categories = classify_articles(articles)
            # print (categories)
            if len(categories) != len(articles):
                print(f"Warning: Mismatch between articles ({len(articles)}) and categories ({len(categories)})")
                continue

            save_category_articles(articles, categories)
            
            elapsed_time = time.time() - start_time
            # print(f"Successfully processed {len(articles)} articles in {elapsed_time:.2f} seconds")
            # print(f"Average time per article: {elapsed_time/len(articles):.2f} seconds")
            
            # Brief pause before next batch
            time.sleep(2)
            
        except KeyboardInterrupt:
            print("\nProcess interrupted by user")
            break
        except Exception as e:
            print(f"Error in main loop: {str(e)}")
            print("Waiting 30 seconds before retrying...")
            time.sleep(30)

if __name__ == "__main__":
    main()