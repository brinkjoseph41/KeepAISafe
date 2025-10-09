#!/usr/bin/env python3
"""
CSV Export Cron Job
This script should be run periodically (e.g., every hour) to process scheduled CSV exports.
"""

import requests
import sys
import os
from datetime import datetime

# Add the parent directory to the path so we can import from main
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def main():
    """Main function to trigger scheduled exports"""
    try:
        # Get the API host and port from environment or use defaults
        api_host = os.getenv("API_HOST", "localhost")
        api_port = os.getenv("API_PORT", "8800")
        api_url = f"http://{api_host}:{api_port}/subscriptions/csv/process-scheduled"
        
        print(f"[{datetime.now()}] Processing scheduled CSV exports...")
        
        # Make the API call to process scheduled exports
        response = requests.post(api_url, timeout=300)  # 5 minute timeout
        
        if response.status_code == 200:
            result = response.json()
            print(f"[{datetime.now()}] Success: {result['message']}")
            print(f"  - Processed: {result['processed']}")
            print(f"  - Failed: {result['failed']}")
            print(f"  - Total Due: {result['total_due']}")
        else:
            print(f"[{datetime.now()}] Error: HTTP {response.status_code}")
            print(f"  Response: {response.text}")
            sys.exit(1)
            
    except requests.exceptions.RequestException as e:
        print(f"[{datetime.now()}] Network error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"[{datetime.now()}] Unexpected error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
