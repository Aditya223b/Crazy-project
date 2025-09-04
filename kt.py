"""
AI Tutor Knowledge Base Framework for Indian K-12 Students
=========================================================

This framework provides a structured approach to build a comprehensive
knowledge base for personalized AI tutoring.
"""

import requests
from bs4 import BeautifulSoup
import json
import sqlite3
from dataclasses import dataclass, asdict
from typing import List, Dict, Optional
import time
import logging
from urllib.parse import urljoin, urlparse
import re
from pathlib import Path
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ContentItem:
    """Represents a single piece of educational content"""
    id: str
    class_level: int
    subject: str
    chapter: str
    topic: str
    content_type: str  # 'text', 'image', 'video', 'exercise', 'example'
    title: str
    content: str
    difficulty_level: str  # 'beginner', 'intermediate', 'advanced'
    learning_objectives: List[str]
    prerequisites: List[str]
    metadata: Dict

@dataclass
class Question:
    """Represents a question with solution"""
    id: str
    content_item_id: str
    question_text: str
    question_type: str  # 'mcq', 'short_answer', 'long_answer', 'numerical'
    options: List[str]  # For MCQ
    correct_answer: str
    solution: str
    difficulty_level: str
    marks: int

class KnowledgeBaseBuilder:
    """Main class for building the knowledge base"""
    
    def __init__(self, db_path: str = "knowledge_base.db"):
        self.db_path = db_path
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        # Configure retries with exponential backoff for transient errors
        retry_strategy = Retry(
            total=5,
            connect=5,
            read=5,
            backoff_factor=1.5,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS"]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        self.init_database()
    
    def save_content_item(self, item: 'ContentItem') -> None:
        """Persist a ContentItem into the SQLite database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            '''
            INSERT OR REPLACE INTO content_items (
                id, class_level, subject, chapter, topic,
                content_type, title, content, difficulty_level,
                learning_objectives, prerequisites, metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''',
            (
                item.id,
                item.class_level,
                item.subject,
                item.chapter,
                item.topic,
                item.content_type,
                item.title,
                item.content,
                item.difficulty_level,
                json.dumps(item.learning_objectives),
                json.dumps(item.prerequisites),
                json.dumps(item.metadata),
            )
        )
        conn.commit()
        conn.close()
        logger.debug(f"Saved content item {item.id}")
    
    def init_database(self):
        """Initialize SQLite database with proper schema"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create tables
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS content_items (
                id TEXT PRIMARY KEY,
                class_level INTEGER,
                subject TEXT,
                chapter TEXT,
                topic TEXT,
                content_type TEXT,
                title TEXT,
                content TEXT,
                difficulty_level TEXT,
                learning_objectives TEXT,  -- JSON array
                prerequisites TEXT,        -- JSON array
                metadata TEXT,             -- JSON object
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS questions (
                id TEXT PRIMARY KEY,
                content_item_id TEXT,
                question_text TEXT,
                question_type TEXT,
                options TEXT,              -- JSON array
                correct_answer TEXT,
                solution TEXT,
                difficulty_level TEXT,
                marks INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (content_item_id) REFERENCES content_items (id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS learning_paths (
                id TEXT PRIMARY KEY,
                from_topic TEXT,
                to_topic TEXT,
                prerequisite_level TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
        logger.info("Database initialized successfully")

class NCERTScraper:
    """Specialized scraper for NCERT textbooks"""
    
    def __init__(self, kb_builder: KnowledgeBaseBuilder):
        self.kb = kb_builder
        self.base_urls = {
            'ncert': 'https://ncert.nic.in/textbook.php',
            'epathshala': 'https://epathshala.nic.in/',
            'diksha': 'https://diksha.gov.in/'
        }
    
    def scrape_ncert_math_class_10(self):
        """Example: Scrape NCERT Class 10 Mathematics"""
        logger.info("Starting NCERT Class 10 Math scraping...")
        
        # NCERT Class 10 Math chapters
        chapters = {
            "Real Numbers": "https://ncert.nic.in/textbook.php?jemh1=1-14",
            "Polynomials": "https://ncert.nic.in/textbook.php?jemh1=2-14",
            "Pair of Linear Equations": "https://ncert.nic.in/textbook.php?jemh1=3-14",
            "Quadratic Equations": "https://ncert.nic.in/textbook.php?jemh1=4-14",
            "Arithmetic Progressions": "https://ncert.nic.in/textbook.php?jemh1=5-14",
            "Triangles": "https://ncert.nic.in/textbook.php?jemh1=6-14",
            "Coordinate Geometry": "https://ncert.nic.in/textbook.php?jemh1=7-14",
            "Introduction to Trigonometry": "https://ncert.nic.in/textbook.php?jemh1=8-14",
            "Some Applications of Trigonometry": "https://ncert.nic.in/textbook.php?jemh1=9-14",
            "Circles": "https://ncert.nic.in/textbook.php?jemh1=10-14",
            "Constructions": "https://ncert.nic.in/textbook.php?jemh1=11-14",
            "Areas Related to Circles": "https://ncert.nic.in/textbook.php?jemh1=12-14",
            "Surface Areas and Volumes": "https://ncert.nic.in/textbook.php?jemh1=13-14",
            "Statistics": "https://ncert.nic.in/textbook.php?jemh1=14-14",
            "Probability": "https://ncert.nic.in/textbook.php?jemh1=15-14"
        }
        
        for chapter_name, url in chapters.items():
            try:
                self.scrape_chapter(chapter_name, url, class_level=10, subject="Mathematics")
                time.sleep(2)  # Be respectful to the server
            except Exception as e:
                logger.error(f"Error scraping {chapter_name}: {e}")
    
    def scrape_chapter(self, chapter_name: str, url: str, class_level: int, subject: str):
        """Scrape a specific chapter"""
        logger.info(f"Scraping {chapter_name}...")
        
        try:
            response = self.kb.session.get(url, timeout=15)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extract topics and content
            topics = self.extract_topics(soup, chapter_name)
            
            for topic in topics:
                content_item = ContentItem(
                    id=f"{class_level}_{subject}_{chapter_name}_{topic['name']}".replace(" ", "_").lower(),
                    class_level=class_level,
                    subject=subject,
                    chapter=chapter_name,
                    topic=topic['name'],
                    content_type='text',
                    title=topic['title'],
                    content=topic['content'],
                    difficulty_level=self.assess_difficulty(topic['content']),
                    learning_objectives=topic.get('objectives', []),
                    prerequisites=topic.get('prerequisites', []),
                    metadata={'source': 'NCERT', 'url': url}
                )
                
                self.save_content_item(content_item)
                
        except Exception as e:
            logger.error(f"Error scraping chapter {chapter_name}: {e}")
    
    def extract_topics(self, soup: BeautifulSoup, chapter_name: str) -> List[Dict]:
        """Extract topics from a chapter page"""
        topics = []
        
        # Look for topic headings (adjust selectors based on actual NCERT structure)
        topic_headers = soup.find_all(['h2', 'h3', 'h4'], class_=re.compile(r'topic|heading'))
        
        for header in topic_headers:
            topic_name = header.get_text().strip()
            content_elements = []
            
            # Get content following the header
            next_element = header.find_next_sibling()
            while next_element and next_element.name not in ['h1', 'h2', 'h3', 'h4']:
                if next_element.name in ['p', 'div', 'ul', 'ol']:
                    content_elements.append(next_element.get_text().strip())
                next_element = next_element.find_next_sibling()
            
            if content_elements:
                topics.append({
                    'name': topic_name,
                    'title': f"{chapter_name}: {topic_name}",
                    'content': '\n\n'.join(content_elements),
                    'objectives': self.extract_learning_objectives(content_elements),
                    'prerequisites': self.identify_prerequisites(topic_name, chapter_name)
                })
        
        # Fallback: if no structured headers matched, aggregate main page paragraphs
        if not topics:
            paragraphs = [p.get_text().strip() for p in soup.find_all('p') if p.get_text(strip=True)]
            text = '\n\n'.join(paragraphs[:50])  # keep it bounded
            if text:
                topics.append({
                    'name': 'Overview',
                    'title': f"{chapter_name}: Overview",
                    'content': text,
                    'objectives': self.extract_learning_objectives(paragraphs[:10]),
                    'prerequisites': []
                })
        
        return topics
    
    def assess_difficulty(self, content: str) -> str:
        """Assess difficulty level based on content analysis"""
        # Simple heuristic - can be enhanced with ML models
        if any(word in content.lower() for word in ['theorem', 'proof', 'derivation', 'complex']):
            return 'advanced'
        elif any(word in content.lower() for word in ['example', 'solve', 'calculate']):
            return 'intermediate'
        else:
            return 'beginner'
    
    def extract_learning_objectives(self, content_elements: List[str]) -> List[str]:
        """Extract learning objectives from content"""
        objectives = []
        for content in content_elements:
            if 'objective' in content.lower() or 'learn' in content.lower():
                # Extract objectives (simplified)
                sentences = content.split('.')
                for sentence in sentences:
                    if any(word in sentence.lower() for word in ['understand', 'learn', 'know', 'apply']):
                        objectives.append(sentence.strip())
        return objectives[:3]  # Limit to 3 objectives
    
    def identify_prerequisites(self, topic_name: str, chapter_name: str) -> List[str]:
        """Identify prerequisite topics"""
        # This would be enhanced with a knowledge graph
        prerequisites_map = {
            "Quadratic Equations": ["Linear Equations", "Polynomials"],
            "Trigonometry": ["Triangles", "Coordinate Geometry"],
            "Statistics": ["Probability"]
        }
        return prerequisites_map.get(topic_name, [])

class QuestionBankScraper:
    """Scraper for question banks and previous year papers"""
    
    def __init__(self, kb_builder: KnowledgeBaseBuilder):
        self.kb = kb_builder
    
    def scrape_previous_year_papers(self):
        """Scrape previous year question papers"""
        # Sources: CBSE official, various educational websites
        sources = [
            "https://cbseacademic.nic.in/",
            "https://www.cbse.gov.in/",
            # Add more sources
        ]
        
        for source in sources:
            try:
                self.scrape_source_questions(source)
            except Exception as e:
                logger.error(f"Error scraping questions from {source}: {e}")
    
    def scrape_source_questions(self, source_url: str):
        """Scrape questions from a specific source"""
        # Implementation would depend on the specific website structure
        pass

class ContentProcessor:
    """Process and enhance scraped content"""
    
    def __init__(self, kb_builder: KnowledgeBaseBuilder):
        self.kb = kb_builder
    
    def enhance_content(self, content_item: ContentItem) -> ContentItem:
        """Enhance content with additional metadata and processing"""
        # Add more sophisticated content analysis
        content_item.metadata.update({
            'word_count': len(content_item.content.split()),
            'complexity_score': self.calculate_complexity(content_item.content),
            'keywords': self.extract_keywords(content_item.content)
        })
        return content_item
    
    def calculate_complexity(self, content: str) -> float:
        """Calculate content complexity score"""
        # Simple complexity calculation
        words = content.split()
        avg_word_length = sum(len(word) for word in words) / len(words) if words else 0
        return min(avg_word_length / 10, 1.0)  # Normalize to 0-1
    
    def extract_keywords(self, content: str) -> List[str]:
        """Extract important keywords from content"""
        # Simple keyword extraction - can be enhanced with NLP
        words = re.findall(r'\b[a-zA-Z]{4,}\b', content.lower())
        word_freq = {}
        for word in words:
            word_freq[word] = word_freq.get(word, 0) + 1
        
        # Return top 5 most frequent words
        return sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:5]

# Main execution
if __name__ == "__main__":
    # Initialize the knowledge base builder
    kb = KnowledgeBaseBuilder()
    
    # Initialize scrapers
    ncert_scraper = NCERTScraper(kb)
    question_scraper = QuestionBankScraper(kb)
    processor = ContentProcessor(kb)
    
    # Start scraping (example with Class 10 Math)
    print("�� Starting Knowledge Base Construction...")
    print("📚 Phase 1: NCERT Content Scraping")
    
    # Scrape NCERT Class 10 Mathematics
    ncert_scraper.scrape_ncert_math_class_10()
    
    print("✅ Knowledge base construction completed!")
    print("📊 Check knowledge_base.db for stored content")
