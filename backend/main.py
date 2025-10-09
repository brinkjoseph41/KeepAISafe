from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, timedelta
import psycopg2
from psycopg2.extras import RealDictCursor
import os
from dotenv import load_dotenv
from spam_filter import spam_filter
import ipaddress
import csv
import io
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders

# Load environment variables from .env file
load_dotenv()

# Pydantic models for CSV subscriptions
class SubscriptionRequest(BaseModel):
    email: str
    frequency: str  # 'daily', 'weekly', 'monthly'
    categories: List[str]
    countries: Optional[List[str]] = None
    severities: Optional[List[str]] = None
    format: str  # 'csv', 'json'
    includeMetadata: bool = True
    notes: Optional[str] = None

class SubscriptionResponse(BaseModel):
    id: int
    email: str
    frequency: str
    categories: List[str]
    countries: Optional[List[str]]
    severities: Optional[List[str]]
    format: str
    includeMetadata: bool
    notes: Optional[str]
    status: str
    created_at: datetime
    last_export: Optional[datetime]
    next_export: Optional[datetime]

# Admin IP whitelist - can be configured via environment variable
ADMIN_ALLOWED_IPS = os.getenv("ADMIN_ALLOWED_IPS", "127.0.0.1,::1,localhost,108.181.255.9").split(",")

def get_client_ip(request: Request) -> str:
    """Extract the real client IP from request headers"""
    # Check for forwarded IP first (common in production behind proxies)
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        # X-Forwarded-For can contain multiple IPs, take the first one
        return forwarded_for.split(",")[0].strip()
    
    # Check for real IP header
    real_ip = request.headers.get("x-real-ip")
    if real_ip:
        return real_ip.strip()
    
    # Fallback to direct client IP
    if request.client:
        return request.client.host
    
    return "unknown"

def is_admin_ip_allowed(client_ip: str) -> bool:
    return True
    """Check if the client IP is in the admin whitelist"""
    if client_ip == "unknown":
        return False
    
    # Handle localhost variations
    if client_ip in ["localhost", "127.0.0.1", "::1"]:
        return any(ip.strip() in ["localhost", "127.0.0.1", "::1"] for ip in ADMIN_ALLOWED_IPS)
    
    # Check exact IP matches
    for allowed_ip in ADMIN_ALLOWED_IPS:
        allowed_ip = allowed_ip.strip()
        if allowed_ip == client_ip:
            return True
        
        # Check if it's a CIDR range
        try:
            if "/" in allowed_ip:
                network = ipaddress.ip_network(allowed_ip, strict=False)
                if ipaddress.ip_address(client_ip) in network:
                    return True
        except (ipaddress.AddressValueError, ValueError):
            # Skip invalid IP formats
            continue
    
    return False

# Email configuration
SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "joseph@keepaisafe.org")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "fqhj mgkq rvjc pxho")
FROM_EMAIL = os.getenv("FROM_EMAIL", SMTP_USERNAME)

def send_confirmation_email(to_email: str, subscription_info: dict):
    """Send subscription confirmation email"""
    try:
        msg = MIMEMultipart()
        msg['From'] = FROM_EMAIL
        msg['To'] = to_email
        msg['Subject'] = "AI Incident Data Subscription Confirmed"

        # Format subscription details for email
        categories_list = ', '.join(subscription_info['categories'])
        countries_list = 'All countries worldwide' if not subscription_info.get('countries') or len(subscription_info.get('countries', [])) == 0 else ', '.join(subscription_info['countries'])
        severities_list = 'All severity levels' if not subscription_info.get('severities') or len(subscription_info.get('severities', [])) == 0 else ', '.join(subscription_info['severities'])
        
        next_export = subscription_info.get('next_export')
        next_export_str = next_export.strftime('%Y-%m-%d at %H:%M UTC') if next_export else 'To be scheduled'

        # Email body
        body = f"""
Hello,

Thank you for subscribing to AI Incident Data exports! Your subscription has been successfully created.

SUBSCRIPTION DETAILS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📧 Email: {to_email}
📅 Frequency: {subscription_info['frequency'].title()} exports
📊 Format: {subscription_info['format'].upper()}
📋 Include Metadata: {'Yes' if subscription_info.get('include_metadata', True) else 'No'}

FILTERS APPLIED:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🏷️  Categories: {categories_list}

🌍 Countries: {countries_list}

⚠️  Severity Levels: {severities_list}

WHAT HAPPENS NEXT:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

✅ Your subscription is now active
📅 Next export scheduled: {next_export_str}
📧 You'll receive exports automatically based on your frequency setting
📊 Each export will contain the latest incident data matching your filters
🔧 You can contact support to modify or cancel your subscription anytime

If you have any questions or need to make changes to your subscription, please contact our support team.

Best regards,
AI Incident Tracker Team

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
This is an automated confirmation email. Please do not reply to this message.
        """
        
        msg.attach(MIMEText(body, 'plain'))

        # Send email
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(SMTP_USERNAME, SMTP_PASSWORD)
        text = msg.as_string()
        server.sendmail(FROM_EMAIL, to_email, text)
        server.quit()
        
        return True
    except Exception as e:
        print(f"Error sending confirmation email: {e}")
        return False

def send_csv_email(to_email: str, csv_data: str, filename: str, subscription_info: dict):
    """Send CSV data via email"""
    try:
        msg = MIMEMultipart()
        msg['From'] = FROM_EMAIL
        msg['To'] = to_email
        msg['Subject'] = f"AI Incident Data Export - {subscription_info['frequency'].title()}"

        # Email body
        body = f"""
Hello,

Your {subscription_info['frequency']} AI incident data export is ready!

Export Details:
- Format: {subscription_info['format'].upper()}
- Categories: {', '.join(subscription_info['categories'])}
- Countries: {'All' if not subscription_info.get('countries') else ', '.join(subscription_info['countries'])}
- Severities: {'All' if not subscription_info.get('severities') else ', '.join(subscription_info['severities'])}
- Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

The data is attached as a {subscription_info['format'].upper()} file.

Best regards,
AI Incident Tracker Team
        """
        
        msg.attach(MIMEText(body, 'plain'))

        # Attach CSV file
        attachment = MIMEBase('application', 'octet-stream')
        attachment.set_payload(csv_data.encode())
        encoders.encode_base64(attachment)
        attachment.add_header(
            'Content-Disposition',
            f'attachment; filename= {filename}'
        )
        msg.attach(attachment)

        # Send email
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(SMTP_USERNAME, SMTP_PASSWORD)
        text = msg.as_string()
        server.sendmail(FROM_EMAIL, to_email, text)
        server.quit()
        
        return True
    except Exception as e:
        print(f"Error sending email: {e}")
        return False

def generate_csv_export(filters: dict, format_type: str = 'csv', include_metadata: bool = True) -> str:
    """Generate CSV export based on filters"""
    try:
        conn = get_pg_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        # Build query based on filters
        base_query = """
            SELECT title, description, url, severity, date, country, category, created_at
            FROM sources 
            WHERE status = 'approved' AND category IS NOT NULL AND category != '' AND category != 'N/A'
        """
        
        params = []
        conditions = []
        
        if filters.get('categories'):
            category_conditions = []
            for category in filters['categories']:
                category_conditions.append("category LIKE %s")
                params.append(f"{category}%")
            conditions.append(f"({' OR '.join(category_conditions)})")
        
        if filters.get('severities'):
            severity_conditions = []
            for severity in filters['severities']:
                severity_conditions.append("severity = %s")
                params.append(severity)
            conditions.append(f"({' OR '.join(severity_conditions)})")
        
        if filters.get('countries'):
            # Countries are stored as arrays, so we need to check if any match
            country_conditions = []
            for country in filters['countries']:
                country_conditions.append("%s = ANY(country)")
                params.append(country)
            conditions.append(f"({' OR '.join(country_conditions)})")
        
        if conditions:
            base_query += " AND " + " AND ".join(conditions)
        
        base_query += " ORDER BY date DESC, created_at DESC"
        
        cur.execute(base_query, params)
        results = cur.fetchall()
        
        cur.close()
        conn.close()
        
        # Generate CSV
        output = io.StringIO()
        
        if include_metadata:
            # Add metadata header
            output.write(f"# AI Incident Data Export\n")
            output.write(f"# Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            output.write(f"# Total Records: {len(results)}\n")
            output.write(f"# Filters Applied:\n")
            if filters.get('categories'):
                output.write(f"#   Categories: {', '.join(filters['categories'])}\n")
            if filters.get('severities'):
                output.write(f"#   Severities: {', '.join(filters['severities'])}\n")
            if filters.get('countries'):
                output.write(f"#   Countries: {', '.join(filters['countries'])}\n")
            output.write(f"#\n")
        
        if results:
            writer = csv.DictWriter(output, fieldnames=results[0].keys())
            writer.writeheader()
            
            for row in results:
                # Convert array fields to comma-separated strings
                processed_row = dict(row)
                if processed_row.get('country') and isinstance(processed_row['country'], list):
                    processed_row['country'] = ', '.join(processed_row['country'])
                writer.writerow(processed_row)
        
        return output.getvalue()
        
    except Exception as e:
        print(f"Error generating CSV: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating export: {str(e)}")

def calculate_next_export(frequency: str, last_export: Optional[datetime] = None) -> datetime:
    """Calculate next export date based on frequency"""
    base_date = last_export or datetime.now()
    
    if frequency == 'daily':
        return base_date + timedelta(days=1)
    elif frequency == 'weekly':
        return base_date + timedelta(weeks=1)
    elif frequency == 'monthly':
        # Add roughly 30 days for monthly
        return base_date + timedelta(days=30)
    else:
        return base_date + timedelta(days=7)  # Default to weekly

# Database connection function using environment variables
def get_pg_connection():
    return psycopg2.connect(
        dbname=os.getenv("DB_NAME", "defaultdb"),
        user=os.getenv("DB_USER", "avnadmin"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", "5432")),
        sslmode=os.getenv("DB_SSLMODE", "require")
    )

app = FastAPI(title="Articles API", description="API for filtering sources", version="1.0.0")
# Configure CORS from environment variables
cors_origins = os.getenv("CORS_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    return {"message": "Articles API is running"}

@app.get("/admin/check-access")
async def check_admin_access(request: Request):
    """
    Check if the current IP address has admin access
    """
    client_ip = get_client_ip(request)
    is_allowed = is_admin_ip_allowed(client_ip)
    
    return {
        "allowed": is_allowed,
        "client_ip": client_ip,
        "message": "Access granted" if is_allowed else "Access denied - IP not whitelisted"
    }

# CSV Subscription endpoints
@app.post("/subscriptions/csv", response_model=dict)
async def create_csv_subscription(subscription: SubscriptionRequest):
    """
    Create a new CSV subscription
    """
    try:
        conn = get_pg_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        # Create subscriptions table if it doesn't exist
        cur.execute("""
            CREATE TABLE IF NOT EXISTS csv_subscriptions (
                id SERIAL PRIMARY KEY,
                email VARCHAR(255) NOT NULL,
                frequency VARCHAR(20) NOT NULL,
                categories TEXT[] NOT NULL,
                countries TEXT[],
                severities TEXT[],
                format VARCHAR(10) NOT NULL DEFAULT 'csv',
                include_metadata BOOLEAN DEFAULT TRUE,
                notes TEXT,
                status VARCHAR(20) DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_export TIMESTAMP,
                next_export TIMESTAMP
            );
        """)
        
        # Calculate next export date
        next_export = calculate_next_export(subscription.frequency)
        
        # Insert subscription
        insert_query = """
            INSERT INTO csv_subscriptions 
            (email, frequency, categories, countries, severities, format, include_metadata, notes, next_export)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id, email, frequency, categories, countries, severities, format, 
                     include_metadata, notes, status, created_at, last_export, next_export
        """
        
        cur.execute(insert_query, (
            subscription.email,
            subscription.frequency,
            subscription.categories,
            subscription.countries or [],
            subscription.severities or [],
            subscription.format,
            subscription.includeMetadata,
            subscription.notes,
            next_export
        ))
        
        result = cur.fetchone()
        conn.commit()
        cur.close()
        conn.close()
        
        # Send confirmation email
        subscription_data = dict(result)
        confirmation_sent = send_confirmation_email(subscription.email, subscription_data)
        
        return {
            "message": "Subscription created successfully",
            "subscription": subscription_data,
            "confirmation_email_sent": confirmation_sent
        }
        
    except psycopg2.Error as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get("/subscriptions/csv/{email}")
async def get_subscriptions_by_email(email: str):
    """
    Get all subscriptions for an email address
    """
    try:
        conn = get_pg_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        query = """
            SELECT id, email, frequency, categories, countries, severities, format,
                   include_metadata, notes, status, created_at, last_export, next_export
            FROM csv_subscriptions
            WHERE email = %s AND status != 'deleted'
            ORDER BY created_at DESC
        """
        
        cur.execute(query, (email,))
        results = cur.fetchall()
        
        cur.close()
        conn.close()
        
        return [dict(row) for row in results]
        
    except psycopg2.Error as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.post("/subscriptions/csv/{subscription_id}/export")
async def trigger_manual_export(subscription_id: int):
    """
    Trigger a manual export for a subscription
    """
    try:
        conn = get_pg_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        # Get subscription details
        query = """
            SELECT id, email, frequency, categories, countries, severities, format,
                   include_metadata, notes, status
            FROM csv_subscriptions
            WHERE id = %s AND status = 'active'
        """
        
        cur.execute(query, (subscription_id,))
        subscription = cur.fetchone()
        
        if not subscription:
            cur.close()
            conn.close()
            raise HTTPException(status_code=404, detail="Active subscription not found")
        
        subscription = dict(subscription)
        
        # Generate export
        filters = {
            'categories': subscription['categories'],
            'countries': subscription['countries'],
            'severities': subscription['severities']
        }
        
        csv_data = generate_csv_export(filters, subscription['format'], subscription['include_metadata'])
        filename = f"ai_incidents_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{subscription['format']}"
        
        # Send email
        email_sent = send_csv_email(subscription['email'], csv_data, filename, subscription)
        
        # Update last export time
        if email_sent:
            update_query = """
                UPDATE csv_subscriptions 
                SET last_export = CURRENT_TIMESTAMP, next_export = %s
                WHERE id = %s
            """
            next_export = calculate_next_export(subscription['frequency'])
            cur.execute(update_query, (next_export, subscription_id))
            conn.commit()
        
        cur.close()
        conn.close()
        
        return {
            "message": "Export triggered successfully" if email_sent else "Export generated but email failed",
            "email_sent": email_sent,
            "filename": filename,
            "record_count": csv_data.count('\n') - (7 if subscription['include_metadata'] else 1)  # Rough count
        }
        
    except psycopg2.Error as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.post("/subscriptions/csv/process-scheduled")
async def process_scheduled_exports():
    """
    Process all scheduled CSV exports (to be called by cron job)
    """
    try:
        conn = get_pg_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        # Get all active subscriptions that are due for export
        query = """
            SELECT id, email, frequency, categories, countries, severities, format,
                   include_metadata, notes, next_export
            FROM csv_subscriptions
            WHERE status = 'active' 
            AND next_export <= CURRENT_TIMESTAMP
        """
        
        cur.execute(query)
        due_subscriptions = cur.fetchall()
        
        processed_count = 0
        failed_count = 0
        
        for subscription in due_subscriptions:
            subscription = dict(subscription)
            
            try:
                # Generate export
                filters = {
                    'categories': subscription['categories'],
                    'countries': subscription['countries'],
                    'severities': subscription['severities']
                }
                
                csv_data = generate_csv_export(filters, subscription['format'], subscription['include_metadata'])
                filename = f"ai_incidents_{subscription['frequency']}_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{subscription['format']}"
                
                # Send email
                email_sent = send_csv_email(subscription['email'], csv_data, filename, subscription)
                
                if email_sent:
                    # Update last export and calculate next export
                    next_export = calculate_next_export(subscription['frequency'], datetime.now())
                    update_query = """
                        UPDATE csv_subscriptions 
                        SET last_export = CURRENT_TIMESTAMP, next_export = %s
                        WHERE id = %s
                    """
                    cur.execute(update_query, (next_export, subscription['id']))
                    processed_count += 1
                else:
                    failed_count += 1
                    
            except Exception as e:
                print(f"Error processing subscription {subscription['id']}: {e}")
                failed_count += 1
        
        conn.commit()
        cur.close()
        conn.close()
        
        return {
            "message": f"Processed {processed_count} subscriptions, {failed_count} failed",
            "processed": processed_count,
            "failed": failed_count,
            "total_due": len(due_subscriptions)
        }
        
    except psycopg2.Error as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.post("/sources/manual", response_model=dict)
async def create_manual_source(request: dict):
    """
    Create a manual source entry with spam filtering
    """
    try:
        # Extract required fields for spam filtering
        title = request.get("title", "")
        description = request.get("description", "")
        url = request.get("url", "")
        
        # Perform spam filtering
        spam_analysis = spam_filter.get_spam_analysis(title, description, url)
        initial_status = spam_analysis["status"]  # 'junk' if spam, 'pending' if legitimate
        
        conn = get_pg_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        # Create sources table if it doesn't exist, including status column
        cur.execute("""
            CREATE TABLE IF NOT EXISTS sources (
                id SERIAL PRIMARY KEY,
                title TEXT,
                url TEXT,
                severity TEXT,
                description TEXT,
                date DATE,
                country TEXT[],
                category TEXT,
                manual BOOLEAN,
                status VARCHAR(20) DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        # Add status column if it doesn't exist (for existing databases)
        cur.execute("""
            ALTER TABLE sources 
            ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'pending'
        """)
        
        # Insert the manual source into the sources table with spam filtering status
        insert_query = """
            INSERT INTO sources (title, url, severity, description, date, country, category, manual, status, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
            RETURNING id, title, description, status, created_at;
        """
        
        # Use provided date or current date
        if request.get("date"):
            try:
                pub_date = datetime.strptime(request.get("date"), '%Y-%m-%d').date()
            except ValueError:
                pub_date = datetime.now().date()
        else:
            pub_date = datetime.now().date()
        
        cur.execute(insert_query, (
            title,
            url,
            request.get("severity"),
            description,
            pub_date,
            request.get("country"),
            request.get("category"),
            True,
            initial_status
        ))
        
        result = cur.fetchone()
        conn.commit()
        cur.close()
        conn.close()
        
        # Return appropriate message based on spam filtering result
        if initial_status == "junk":
            return {
                "message": "Report submitted but flagged as potential spam/junk",
                "status": "junk",
                "filtered": True
            }
        else:
            return {
                "message": "Manual source created successfully",
                "status": "pending",
                "filtered": False
            }
        
    except psycopg2.Error as e:
        print (e)
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    except Exception as e:
        print (e)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.post("/articles/statistics")
async def get_article_statistics(req: Request):
    """
    Get statistics for sources based on provided criteria
    """
    try:
        filters = await req.json()
        filters = filters.get("filters", {})
        print ("^^^", filters)
        conn = get_pg_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        stats_query = """SELECT
                COUNT(*) AS total_incidents,
                COUNT(*) FILTER (WHERE severity = 'Death') AS total_deaths,
                COUNT(*) FILTER (WHERE severity = 'Accident') AS total_accidents,
                COUNT(*) FILTER (WHERE date = CURRENT_DATE) AS today_incidents
            FROM
                sources
            WHERE category IS NOT NULL AND category != '' AND category != 'N/A' AND status = 'approved'
            AND category <> 'N/A';"""
        cur.execute(stats_query)
        rows = cur.fetchall()
        stats = dict(rows[0])
        print ("#####", stats)

        severity_query = ''
        date_query = ''
        category_query = ''
        country_query = ''

        severity_query = ' OR '.join(list(map(lambda severity: f"severity = '{severity}'", list(filters.get("severities", [])))))
        if severity_query:
            severity_query = f" AND ({severity_query})"

        if filters.get("dateRange", {}).get("start") and filters.get("dateRange", {}).get("end"):
            date_query = f" AND date BETWEEN '{filters.get('dateRange', {}).get('start')}' AND '{filters.get('dateRange', {}).get('end')}'"
        elif filters.get("dateRange", {}).get("start"):
            date_query = f" AND date >= '{filters.get('dateRange', {}).get('start')}'"
        elif filters.get("dateRange", {}).get("end"):
            date_query = f" AND date <= '{filters.get('dateRange', {}).get('end')}'"
        else:
            date_query = ''
        
        category_query = ' OR '.join(list(map(lambda category: f"category LIKE '{category}%'", filters.get("categories", []))))
        if category_query:
            category_query = f" AND ({category_query})"

        country_query = ' OR '.join(list(map(lambda country: f"c.country LIKE '{country.lower()}%'", filters.get("countries", []))))
        if country_query:
            country_query = f" AND ({country_query})"
        
        print ("!!", severity_query, date_query, category_query, country_query)
        query = f"""
            SELECT c.country, COUNT(*)
            FROM sources a
            JOIN LATERAL
                unnest(a.country) AS c(country)
                ON TRUE
            WHERE 1=1 {severity_query} {date_query} {category_query} {country_query} AND c.country IS NOT NULL AND category IS NOT NULL AND category <> 'N/A' AND category != '' AND status='approved'
            GROUP BY c.country
        """
        print (query)
        cur.execute(query)
        rows = cur.fetchall()
        counts = rows

        sources_query = f"""
            SELECT title, url, description, date, country, category
            FROM sources
            WHERE 1=1 {severity_query} {date_query} {category_query} AND country IS NOT NULL AND category IS NOT NULL AND category <> 'N/A' AND category != '' AND status='approved'
            ORDER BY id DESC
            LIMIT 50
        """
        cur.execute(sources_query)
        sources = cur.fetchall()
        
        category_count_query = f"""
            SELECT 
                category AS base_category, 
                COUNT(*) AS article_count
            FROM 
                sources
            WHERE 
                1=1 
                {severity_query}
                {date_query}
                {category_query}
                AND country IS NOT NULL
                AND category IS NOT NULL
                AND category <> 'N/A'
                AND category != ''
                AND status='approved'
            GROUP BY 
                base_category
            ORDER BY 
                article_count DESC;
        """
        cur.execute(category_count_query)
        category_counts = cur.fetchall()

        severity_count_query = f"""
            SELECT
                SUM(CASE WHEN severity = 'Death' THEN 1 ELSE 0 END) AS death,
                SUM(CASE WHEN severity = 'Accident' THEN 1 ELSE 0 END) AS accident
            FROM
                sources
            WHERE
                1=1
                {severity_query}
                {date_query}
                {category_query}
                AND country IS NOT NULL
                AND category IS NOT NULL
                AND category <> 'N/A'
                AND category != ''
                AND status='approved';
        """
        cur.execute(severity_count_query)
        severity_counts = cur.fetchall()


        cur.close()
        conn.close()


        # INSERT_YOUR_CODE
        import os

        cron_log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'cron_log.txt')
        latest_cron_time = None
        try:
            with open(cron_log_path, 'r') as f:
                lines = f.readlines()
                # Find the last non-empty line
                for line in reversed(lines):
                    line = line.strip()
                    if not line:
                        continue
                    # Example line: Scraped 189 blogs at 2025-09-22 10:20:02.668257
                    if " at " in line:
                        latest_cron_time = line.split(" at ")[-1]
                        break
        except Exception as e:
            print(f"Could not read cron_log.txt: {e}")
            latest_cron_time = None
        # INSERT_YOUR_CODE
        from datetime import datetime, timedelta

        latest_cron_datetime = None
        if latest_cron_time:
            try:
                latest_cron_datetime = datetime.strptime(latest_cron_time, "%Y-%m-%d %H:%M:%S.%f") + timedelta(hours=2)
            except Exception as e:
                print(f"Could not parse latest_cron_time: {e}")
                latest_cron_datetime = None
        
        if latest_cron_datetime:
            latest_cron_datetime = latest_cron_datetime.replace(minute=0, second=0, microsecond=0)

        return {
            "stats": stats,
            "counts": counts,
            "articles": sources,
            "last_update_time": latest_cron_datetime,
            "category_counts": category_counts,
            "severity_counts": severity_counts
        }
        
    except Exception as e:
        print (e)
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

# Admin endpoints for managing manual reports
@app.get("/admin/reports")
async def get_admin_reports(request: Request):
    """
    Get all manual reports for admin review
    """
    # Check IP access first
    client_ip = get_client_ip(request)
    if not is_admin_ip_allowed(client_ip):
        raise HTTPException(
            status_code=403, 
            detail=f"Access denied. IP {client_ip} is not authorized for admin access."
        )
    
    try:
        conn = get_pg_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        # Add status column if it doesn't exist
        cur.execute("""
            ALTER TABLE sources 
            ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'pending'
        """)
        
        # Get all manual reports from sources table
        query = """
            SELECT id, title, description, url, severity, date, country, category, 
                   created_at, manual, status
            FROM sources
            ORDER BY created_at DESC
        """
        cur.execute(query)
        reports = cur.fetchall()
        
        cur.close()
        conn.close()
        
        # Convert to list of dictionaries
        return [dict(report) for report in reports]
        
    except psycopg2.Error as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.patch("/admin/reports/{report_id}/status")
async def update_report_status(report_id: int, status_request: dict, request: Request):
    """
    Update the status of a manual report (approve, reject, etc.)
    """
    # Check IP access first
    client_ip = get_client_ip(request)
    if not is_admin_ip_allowed(client_ip):
        raise HTTPException(
            status_code=403, 
            detail=f"Access denied. IP {client_ip} is not authorized for admin access."
        )
    
    try:
        status = status_request.get("status")
        if status not in ["pending", "approved", "rejected", "junk"]:
            raise HTTPException(status_code=400, detail="Invalid status")
            
        conn = get_pg_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        # Add status column if it doesn't exist
        cur.execute("""
            ALTER TABLE sources 
            ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'pending'
        """)
        
        # Update the report status
        update_query = """
            UPDATE sources 
            SET status = %s, created_at = CURRENT_TIMESTAMP
            WHERE id = %s
            RETURNING id, title, status
        """
        cur.execute(update_query, (status, report_id))
        result = cur.fetchone()
        
        if not result:
            cur.close()
            conn.close()
            raise HTTPException(status_code=404, detail="Report not found")
            
        conn.commit()
        cur.close()
        conn.close()
        
        return {
            "message": f"Report status updated to {status}",
            "report": dict(result)
        }
        
    except psycopg2.Error as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.put("/admin/reports/{report_id}")
async def update_report_content(report_id: int, update_request: dict, request: Request):
    """
    Update the content of a manual report (title, description, etc.)
    """
    # Check IP access first
    client_ip = get_client_ip(request)
    if not is_admin_ip_allowed(client_ip):
        raise HTTPException(
            status_code=403, 
            detail=f"Access denied. IP {client_ip} is not authorized for admin access."
        )
    
    try:
        # Validate required fields
        title = update_request.get("title")
        description = update_request.get("description")
        url = update_request.get("url", "")
        date = update_request.get("date")
        country = update_request.get("country")
        category = update_request.get("category")
        
        if not all([title, description, date, country, category]):
            raise HTTPException(status_code=400, detail="Missing required fields: title, description, date, country, category")
        
        # Validate date format
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD")
        
        # Validate country format (should be array)
        if isinstance(country, str):
            country = [country]
        elif not isinstance(country, list):
            raise HTTPException(status_code=400, detail="Country must be a string or array of strings")
        
        conn = get_pg_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        # Update the report content
        update_query = """
            UPDATE sources 
            SET title = %s, description = %s, url = %s, date = %s, 
                country = %s, category = %s
            WHERE id = %s
            RETURNING id, title, description, url, date, country, category, status, created_at
        """
        cur.execute(update_query, (title, description, url, date, country, category, report_id))
        result = cur.fetchone()
        
        if not result:
            cur.close()
            conn.close()
            raise HTTPException(status_code=404, detail="Report not found or not a manual report")
        
        conn.commit()
        cur.close()
        conn.close()
        
        return {
            "message": "Report updated successfully",
            "report": dict(result)
        }
        
    except psycopg2.Error as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.delete("/admin/reports/{report_id}")
async def delete_report(report_id: int, request: Request):
    """
    Delete a manual report permanently
    """
    # Check IP access first
    client_ip = get_client_ip(request)
    if not is_admin_ip_allowed(client_ip):
        raise HTTPException(
            status_code=403, 
            detail=f"Access denied. IP {client_ip} is not authorized for admin access."
        )
    
    try:
        conn = get_pg_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        # Delete the report
        delete_query = """
            DELETE FROM sources 
            WHERE id = %s
            RETURNING id, title
        """
        cur.execute(delete_query, (report_id,))
        result = cur.fetchone()
        
        if not result:
            cur.close()
            conn.close()
            raise HTTPException(status_code=404, detail="Report not found")
            
        conn.commit()
        cur.close()
        conn.close()
        
        return {
            "message": "Report deleted successfully",
            "deleted_report": dict(result)
        }
        
    except psycopg2.Error as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get("/admin/stats")
async def get_admin_stats(request: Request):
    """
    Get admin dashboard statistics for manual reports
    """
    # Check IP access first
    client_ip = get_client_ip(request)
    if not is_admin_ip_allowed(client_ip):
        raise HTTPException(
            status_code=403, 
            detail=f"Access denied. IP {client_ip} is not authorized for admin access."
        )
    
    try:
        conn = get_pg_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        # Add status column if it doesn't exist
        cur.execute("""
            ALTER TABLE sources 
            ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'pending'
        """)
        
        # Get statistics
        stats_query = """
            SELECT 
                COUNT(*) as total,
                COUNT(*) FILTER (WHERE status = 'pending' OR status IS NULL) as pending,
                COUNT(*) FILTER (WHERE status = 'approved') as approved,
                COUNT(*) FILTER (WHERE status = 'rejected') as rejected
            FROM sources 
        """
        cur.execute(stats_query)
        stats = cur.fetchone()
        
        cur.close()
        conn.close()
        
        return dict(stats)
        
    except psycopg2.Error as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8800"))
    uvicorn.run(app, host=host, port=port)