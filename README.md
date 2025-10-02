# AI Incident Tracker

**By Keep AI Safe Foundation**

A comprehensive platform for monitoring, classifying, and analyzing AI-related incidents, accidents, and safety issues globally. The system automatically collects news articles, classifies them using AI, and provides real-time dashboards for tracking trends and patterns in AI safety incidents.

![AI Incident Dashboard](https://img.shields.io/badge/Status-Active-green)
![Python](https://img.shields.io/badge/Python-3.8+-blue)
![React](https://img.shields.io/badge/React-18+-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-Latest-green)

## 🌟 Features

### 📊 Real-time Dashboard
- **Global incident tracking** with interactive maps and statistics
- **Category-based filtering** by incident type and severity
- **Country-wise analysis** with geographical visualization
- **Time-series analysis** showing trends over time
- **Live statistics** including death counts, accident rates, and recent incidents

### 🤖 AI-Powered Classification
- **Automated article classification** using OpenAI GPT models
- **Multi-category classification** across 6 major AI domains:
  - Autonomous Mobility (self-driving cars, drones)
  - Industrial & Workplace Robotics
  - Clinical & Medical AI
  - Consumer Chatbots & LLM Advice
  - AI-Generated Manipulation & Abuse
  - Public Safety & Critical Infrastructure
- **Intelligent spam filtering** to prevent junk submissions
- **Batch processing** for efficient large-scale classification

### 📰 Automated News Collection
- **Real-time news scraping** from multiple sources via NewsData.io API
- **Intelligent deduplication** to prevent duplicate incidents
- **Keyword-based filtering** for AI-related incidents
- **Scheduled data collection** with cron job automation

### 📝 Manual Reporting System
- **Community incident reporting** with structured forms
- **Admin review workflow** with approval/rejection capabilities
- **Spam detection** for user-submitted content
- **Multi-status tracking** (pending, approved, rejected, junk)

### 🔌 Public API & Data Access
- **RESTful API** with comprehensive documentation
- **CSV/JSON export** capabilities
- **Email subscription system** for regular data updates
- **API key management** for secure access
- **Flexible filtering** by categories, countries, and date ranges

### 👨‍💼 Administrative Interface
- **Report management** dashboard for reviewing submissions
- **Content editing** capabilities for manual reports
- **Statistics overview** with admin-specific metrics
- **Bulk operations** for efficient content management

## 🏗️ Architecture

```
AI Incident Tracker/
├── backend/                 # FastAPI backend server
│   ├── main.py             # API endpoints and business logic
│   └── spam_filter.py      # AI-powered spam detection
├── frontend/               # React TypeScript frontend
│   ├── src/
│   │   ├── pages/          # Main application pages
│   │   ├── components/     # Reusable UI components
│   │   └── services/       # API service layer
│   └── package.json        # Frontend dependencies
├── classifier/             # AI classification system
│   ├── main.py            # Article classification engine
│   └── config.py          # Classification categories and settings
├── data/                  # Data collection and processing
│   └── NewsData/
│       └── main.py        # News article scraping
├── utils/                 # Utility functions
│   └── main.py           # Deduplication and helpers
└── requirements.txt       # Python dependencies
```

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- Node.js 16+
- PostgreSQL database
- OpenAI API key
- NewsData.io API key

### Backend Setup

1. **Clone and navigate to the project:**
```bash
git clone <repository-url>
cd Project
```

2. **Create virtual environment:**
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies:**
```bash
pip install -r requirements.txt
```

4. **Environment configuration:**
Create a `.env` file in the project root:
```env
# Database Configuration
DB_NAME=your_database_name
DB_USER=your_db_user
DB_PASSWORD=your_db_password
DB_HOST=your_db_host
DB_PORT=5432
DB_SSLMODE=require

# OpenAI Configuration
OPENAI_API_KEY=your_openai_api_key
OPENAI_MODEL_NAME=gpt-4o-mini
OPENAI_MAX_TOKENS=200
OPENAI_TEMPERATURE=0

# API Configuration
API_HOST=0.0.0.0
API_PORT=8800
CORS_ORIGINS=http://localhost:5173,https://your-domain.com

# NewsData.io (update in data/NewsData/main.py)
NEWSDATA_API_KEY=your_newsdata_api_key
```

5. **Start the backend server:**
```bash
cd backend
python main.py
```

The API will be available at `http://localhost:8800`

### Frontend Setup

1. **Navigate to frontend directory:**
```bash
cd frontend
```

2. **Install dependencies:**
```bash
npm install
```

3. **Start development server:**
```bash
npm run dev
```

The frontend will be available at `http://localhost:5173`

### Database Setup

The application will automatically create the required tables:
- `articles` - Stores news articles and classifications
- `sources` - Stores manual reports and submissions

## 🔧 Configuration

### Classification Categories

The system classifies incidents into these categories (defined in `classifier/config.py`):

- **Autonomous Mobility** (Death/Accident)
- **Industrial & Workplace Robotics** (Death/Accident)
- **Clinical & Medical AI** (Death/Accident)
- **Consumer Chatbots & LLM Advice** (Death/Accident)
- **AI-Generated Manipulation & Abuse** (Death/Accident)
- **Public Safety & Critical Infrastructure** (Death/Accident)
- **N/A** (Not AI-related or insufficient information)

### Automated Data Collection

Set up a cron job for regular news collection:
```bash
# Run every hour
0 * * * * cd /path/to/project && python data/NewsData/main.py >> cron_log.txt 2>&1
```

### AI Classification Service

Run the classification service continuously:
```bash
cd classifier
python main.py
```

This will continuously process unclassified articles from the database.

## 📡 API Documentation

### Core Endpoints

#### Get Article Statistics
```http
POST /articles/statistics
Content-Type: application/json

{
  "filters": {
    "severities": ["Death", "Accident"],
    "countries": ["United States", "United Kingdom"],
    "categories": ["Autonomous Mobility"],
    "dateRange": {
      "start": "2024-01-01",
      "end": "2024-12-31"
    }
  }
}
```

#### Submit Manual Report
```http
POST /sources/manual
Content-Type: application/json

{
  "title": "Incident Title",
  "description": "Detailed description of the incident",
  "url": "https://source-url.com",
  "severity": "Death",
  "date": "2024-01-15",
  "country": ["United States"],
  "category": "Autonomous Mobility"
}
```

#### Admin Endpoints
- `GET /admin/reports` - Get all manual reports
- `PATCH /admin/reports/{id}/status` - Update report status
- `PUT /admin/reports/{id}` - Update report content
- `DELETE /admin/reports/{id}` - Delete report
- `GET /admin/stats` - Get admin statistics

## 🛠️ Development

### Project Structure

**Backend (`backend/`)**
- FastAPI application with CORS middleware
- PostgreSQL database integration
- OpenAI-powered spam filtering
- Admin management endpoints

**Frontend (`frontend/`)**
- React 18 with TypeScript
- Vite build system
- Tailwind CSS + shadcn/ui components
- React Query for data fetching
- Interactive dashboards with charts and maps

**AI Classification (`classifier/`)**
- OpenAI GPT-based article classification
- Configurable categories and processing parameters
- Batch processing with rate limiting
- Automatic retry logic with exponential backoff

**Data Collection (`data/`)**
- NewsData.io API integration
- Automated article fetching with keyword filtering
- Duplicate detection and removal
- Database storage with conflict handling

### Key Technologies

- **Backend**: FastAPI, PostgreSQL, psycopg2, OpenAI API
- **Frontend**: React, TypeScript, Vite, Tailwind CSS, shadcn/ui
- **AI/ML**: OpenAI GPT models for classification and spam detection
- **Data**: NewsData.io API, automated scraping, deduplication
- **Infrastructure**: Docker-ready, environment-based configuration

## 📊 Data Flow

1. **News Collection**: Automated scraping from NewsData.io API
2. **Deduplication**: Remove duplicate articles using content similarity
3. **Storage**: Save articles to PostgreSQL database
4. **Classification**: AI-powered categorization using OpenAI GPT
5. **Manual Reports**: Community submissions with spam filtering
6. **Admin Review**: Human oversight for manual submissions
7. **API Access**: Public API for data consumption
8. **Visualization**: Real-time dashboards and analytics

## 🔐 Security Features

- **API Key Management**: Secure key generation and validation
- **Spam Detection**: AI-powered filtering of junk content
- **CORS Protection**: Configurable cross-origin resource sharing
- **Input Validation**: Comprehensive data validation and sanitization
- **Rate Limiting**: Built-in protection against API abuse

## 📈 Monitoring & Analytics

- **Real-time Statistics**: Live incident counts and trends
- **Geographic Analysis**: Country-wise incident distribution
- **Category Breakdown**: Incident types and severity levels
- **Time Series**: Historical trends and pattern analysis
- **Export Capabilities**: CSV/JSON data export for further analysis

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Support

For support, issues, or feature requests:
- Create an issue on GitHub
- Check the API documentation at `/api-docs`
- Review the admin interface at `/admin`

## 🏢 About Keep AI Safe Foundation

Keep AI Safe Foundation is dedicated to promoting the safe and responsible development of artificial intelligence technologies. Through comprehensive monitoring, research, and public awareness initiatives, we work to identify and address potential risks in AI systems before they can cause harm.

Our mission is to create a safer AI future by:
- **Monitoring AI incidents** and safety issues across all domains
- **Researching patterns** and trends in AI-related accidents
- **Promoting transparency** in AI safety reporting
- **Building tools** for the AI safety community
- **Educating stakeholders** about AI risks and mitigation strategies

## 🙏 Acknowledgments

- OpenAI for GPT-based classification capabilities
- NewsData.io for comprehensive news data access
- The open-source community for the excellent tools and libraries used
- Contributors and researchers in the AI safety community

---

**Built with ❤️ for AI Safety by Keep AI Safe Foundation**
