"""
QuantClaw Research - 学术论文追踪与复现系统
自动抓取arXiv量化金融论文，提取可复现算法
"""

import os
import re
import json
import requests
import sqlite3
from datetime import datetime, date
from pathlib import Path
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class ResearchPaper:
    """学术论文数据模型"""
    arxiv_id: str
    title: str
    authors: List[str]
    abstract: str
    url: str
    pdf_url: str
    published_date: date
    categories: List[str]
    primary_category: str
    
    # 分析字段
    integration_potential: str = ""  # 可集成模块
    implementation_difficulty: str = ""  # 复现难度
    expected_benefit: str = ""  # 预期收益
    code_available: bool = False  # 是否有开源代码
    notes: str = ""  # 研究笔记
    status: str = "pending"  # pending/reading/implementing/integrated
    
    def to_dict(self) -> dict:
        return asdict(self)


class ArxivPaperCrawler:
    """
    arXiv论文爬虫
    自动抓取q-fin(量化金融)类别的新论文
    """
    
    ARXIV_API_URL = "http://export.arxiv.org/api/query"
    
    # 关注的量化金融子类别
    QFIN_CATEGORIES = [
        "q-fin.CP",   # Computational Finance
        "q-fin.EC",   # Economics
        "q-fin.GN",   # General Finance
        "q-fin.MF",   # Mathematical Finance
        "q-fin.PM",   # Portfolio Management
        "q-fin.PR",   # Pricing of Securities
        "q-fin.RM",   # Risk Management
        "q-fin.ST",   # Statistical Finance
        "q-fin.TR",   # Trading and Market Microstructure
    ]
    
    # 关键词过滤（与股票分析相关）
    KEYWORDS = [
        "stock", "equity", "portfolio", "trading", "strategy",
        "machine learning", "deep learning", "neural network",
        "time series", "forecasting", "prediction",
        "risk", "volatility", "factor", "momentum",
        "technical analysis", "feature", "indicator",
        "LSTM", "Transformer", "GRU", "CNN", "GNN",
        "reinforcement learning", "RL",
        "entropy", "chaos", "fractal", "hurst",
        "correlation", "network", "graph"
    ]
    
    def __init__(self, db_path: str = "~/.openclaw/workspace/quantclaw/research/papers.db"):
        self.db_path = Path(db_path).expanduser()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_database()
    
    def _init_database(self):
        """初始化论文数据库"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS papers (
                arxiv_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                authors TEXT,
                abstract TEXT,
                url TEXT,
                pdf_url TEXT,
                published_date DATE,
                categories TEXT,
                primary_category TEXT,
                integration_potential TEXT,
                implementation_difficulty TEXT,
                expected_benefit TEXT,
                code_available BOOLEAN DEFAULT 0,
                notes TEXT,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 创建索引
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_date ON papers(published_date)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_status ON papers(status)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_category ON papers(primary_category)')
        
        conn.commit()
        conn.close()
        logger.info(f"Database initialized: {self.db_path}")
    
    def fetch_recent_papers(self, max_results: int = 100, days_back: int = 7) -> List[ResearchPaper]:
        """
        抓取近期论文
        
        Args:
            max_results: 最大抓取数量
            days_back: 抓取最近几天的论文
        """
        papers = []
        
        # 构建查询
        categories_query = " OR ".join([f"cat:{cat}" for cat in self.QFIN_CATEGORIES])
        
        params = {
            "search_query": categories_query,
            "start": 0,
            "max_results": max_results,
            "sortBy": "submittedDate",
            "sortOrder": "descending"
        }
        
        try:
            logger.info(f"Fetching papers from arXiv...")
            response = requests.get(self.ARXIV_API_URL, params=params, timeout=30)
            response.raise_for_status()
            
            # 解析XML响应
            import xml.etree.ElementTree as ET
            root = ET.fromstring(response.content)
            
            # 命名空间
            ns = {
                'atom': 'http://www.w3.org/2005/Atom',
                'arxiv': 'http://arxiv.org/schemas/atom'
            }
            
            for entry in root.findall('atom:entry', ns):
                paper = self._parse_entry(entry, ns)
                if paper and self._is_relevant(paper):
                    papers.append(paper)
                    self._save_paper(paper)
            
            logger.info(f"Fetched {len(papers)} relevant papers")
            
        except Exception as e:
            logger.error(f"Error fetching papers: {e}")
        
        return papers
    
    def _parse_entry(self, entry, ns) -> Optional[ResearchPaper]:
        """解析单个论文条目"""
        try:
            arxiv_id = entry.find('atom:id', ns).text.split('/')[-1]
            title = entry.find('atom:title', ns).text.strip()
            
            authors = []
            for author in entry.findall('atom:author', ns):
                name = author.find('atom:name', ns)
                if name is not None:
                    authors.append(name.text)
            
            abstract = entry.find('atom:summary', ns).text.strip()
            published = entry.find('atom:published', ns).text[:10]
            
            # 获取PDF链接
            pdf_url = None
            for link in entry.findall('atom:link', ns):
                if link.get('title') == 'pdf':
                    pdf_url = link.get('href')
                    break
            
            # 获取分类
            categories = []
            primary_cat = entry.find('arxiv:primary_category', ns)
            if primary_cat is not None:
                categories.append(primary_cat.get('term'))
            
            for cat in entry.findall('atom:category', ns):
                term = cat.get('term')
                if term not in categories:
                    categories.append(term)
            
            return ResearchPaper(
                arxiv_id=arxiv_id,
                title=title,
                authors=authors,
                abstract=abstract,
                url=f"https://arxiv.org/abs/{arxiv_id}",
                pdf_url=pdf_url or f"https://arxiv.org/pdf/{arxiv_id}.pdf",
                published_date=datetime.strptime(published, "%Y-%m-%d").date(),
                categories=categories,
                primary_category=categories[0] if categories else "q-fin.GN"
            )
            
        except Exception as e:
            logger.error(f"Error parsing entry: {e}")
            return None
    
    def _is_relevant(self, paper: ResearchPaper) -> bool:
        """判断论文是否与股票分析相关"""
        text = f"{paper.title} {paper.abstract}".lower()
        
        # 关键词匹配
        keyword_matches = sum(1 for kw in self.KEYWORDS if kw.lower() in text)
        
        # 至少匹配2个关键词
        return keyword_matches >= 2
    
    def _save_paper(self, paper: ResearchPaper):
        """保存论文到数据库"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT OR IGNORE INTO papers 
                (arxiv_id, title, authors, abstract, url, pdf_url, 
                 published_date, categories, primary_category)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                paper.arxiv_id,
                paper.title,
                json.dumps(paper.authors),
                paper.abstract,
                paper.url,
                paper.pdf_url,
                paper.published_date,
                json.dumps(paper.categories),
                paper.primary_category
            ))
            
            conn.commit()
            
        except Exception as e:
            logger.error(f"Error saving paper: {e}")
        finally:
            conn.close()
    
    def search_papers(self, keyword: str, status: Optional[str] = None) -> List[Dict]:
        """搜索论文"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        query = '''
            SELECT * FROM papers 
            WHERE (title LIKE ? OR abstract LIKE ?)
        '''
        params = [f"%{keyword}%", f"%{keyword}%"]
        
        if status:
            query += " AND status = ?"
            params.append(status)
        
        query += " ORDER BY published_date DESC"
        
        cursor.execute(query, params)
        
        columns = [description[0] for description in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        conn.close()
        return results
    
    def update_paper_analysis(self, arxiv_id: str, **kwargs):
        """更新论文分析信息"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        allowed_fields = [
            'integration_potential', 'implementation_difficulty',
            'expected_benefit', 'code_available', 'notes', 'status'
        ]
        
        updates = {k: v for k, v in kwargs.items() if k in allowed_fields}
        updates['updated_at'] = datetime.now()
        
        if updates:
            set_clause = ", ".join([f"{k} = ?" for k in updates.keys()])
            values = list(updates.values()) + [arxiv_id]
            
            cursor.execute(f'''
                UPDATE papers SET {set_clause} WHERE arxiv_id = ?
            ''', values)
            
            conn.commit()
        
        conn.close()
    
    def get_papers_by_status(self, status: str) -> List[Dict]:
        """按状态获取论文"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM papers WHERE status = ? ORDER BY published_date DESC
        ''', (status,))
        
        columns = [description[0] for description in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        conn.close()
        return results
    
    def get_statistics(self) -> Dict:
        """获取论文统计信息"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        stats = {}
        
        # 总数量
        cursor.execute("SELECT COUNT(*) FROM papers")
        stats['total_papers'] = cursor.fetchone()[0]
        
        # 按状态统计
        cursor.execute("SELECT status, COUNT(*) FROM papers GROUP BY status")
        stats['by_status'] = {row[0]: row[1] for row in cursor.fetchall()}
        
        # 按类别统计
        cursor.execute("SELECT primary_category, COUNT(*) FROM papers GROUP BY primary_category")
        stats['by_category'] = {row[0]: row[1] for row in cursor.fetchall()}
        
        # 最近7天新增
        cursor.execute('''
            SELECT COUNT(*) FROM papers 
            WHERE published_date >= date('now', '-7 days')
        ''')
        stats['recent_7days'] = cursor.fetchone()[0]
        
        conn.close()
        return stats


class PaperAnalyzer:
    """
    论文分析器
    自动分析论文的可集成性和实现难度
    """
    
    # 可集成模块关键词
    INTEGRATION_KEYWORDS = {
        'perception': ['feature', 'indicator', 'entropy', 'hurst', 'chaos', 'fractal', 
                      'volatility', 'technical analysis', 'signal'],
        'cognition': ['classification', 'prediction', 'machine learning', 'deep learning',
                     'neural network', 'LSTM', 'Transformer', 'clustering'],
        'decision': ['portfolio', 'strategy', 'optimization', 'allocation', 'factor',
                    'momentum', 'value', 'risk parity'],
        'risk': ['risk', 'CVaR', 'VaR', 'drawdown', 'GARCH', 'extreme value']
    }
    
    # 难度评估关键词
    DIFFICULTY_INDICATORS = {
        'easy': ['simple', 'basic', 'linear', 'regression', 'moving average'],
        'medium': ['neural network', 'LSTM', 'ensemble', 'random forest', 'SVM'],
        'hard': ['Transformer', 'reinforcement learning', 'Bayesian', 'stochastic',
                'partial differential equation', 'optimization']
    }
    
    def analyze_paper(self, paper: ResearchPaper) -> Dict:
        """自动分析单篇论文"""
        text = f"{paper.title} {paper.abstract}".lower()
        
        # 判断可集成模块
        integration_scores = {}
        for module, keywords in self.INTEGRATION_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw.lower() in text)
            integration_scores[module] = score
        
        best_module = max(integration_scores, key=integration_scores.get)
        
        # 判断实现难度
        difficulty = 'medium'  # 默认中等
        for level, keywords in self.DIFFICULTY_INDICATORS.items():
            if any(kw.lower() in text for kw in keywords):
                difficulty = level
                break
        
        # 判断是否有开源代码（基于摘要中的关键词）
        code_indicators = ['github', 'code', 'implementation', 'python', 'available']
        has_code = any(ind in text for ind in code_indicators)
        
        # 预期收益评估
        benefit_score = self._assess_benefit(paper, integration_scores[best_module])
        
        return {
            'integration_potential': best_module,
            'implementation_difficulty': difficulty,
            'expected_benefit': benefit_score,
            'code_available': has_code,
            'module_scores': integration_scores
        }
    
    def _assess_benefit(self, paper: ResearchPaper, module_score: int) -> str:
        """评估预期收益"""
        # 基于发表时间和引用潜力（简化评估）
        if module_score >= 5:
            return "High"
        elif module_score >= 3:
            return "Medium"
        else:
            return "Low"
    
    def batch_analyze(self, crawler: ArxivPaperCrawler, limit: int = 50):
        """批量分析待处理的论文"""
        papers = crawler.get_papers_by_status('pending')[:limit]
        
        for paper_data in papers:
            paper = ResearchPaper(
                arxiv_id=paper_data['arxiv_id'],
                title=paper_data['title'],
                authors=json.loads(paper_data['authors']),
                abstract=paper_data['abstract'],
                url=paper_data['url'],
                pdf_url=paper_data['pdf_url'],
                published_date=datetime.strptime(paper_data['published_date'], "%Y-%m-%d").date(),
                categories=json.loads(paper_data['categories']),
                primary_category=paper_data['primary_category']
            )
            
            analysis = self.analyze_paper(paper)
            
            crawler.update_paper_analysis(
                paper.arxiv_id,
                integration_potential=analysis['integration_potential'],
                implementation_difficulty=analysis['implementation_difficulty'],
                expected_benefit=analysis['expected_benefit'],
                code_available=analysis['code_available'],
                status='analyzed'
            )
            
            logger.info(f"Analyzed: {paper.title[:50]}... -> {analysis['integration_potential']}")


def main():
    """主函数 - 演示论文抓取和分析"""
    print("=" * 80)
    print("QuantClaw Research - arXiv论文追踪系统")
    print("=" * 80)
    
    # 初始化
    crawler = ArxivPaperCrawler()
    analyzer = PaperAnalyzer()
    
    # 获取统计
    stats = crawler.get_statistics()
    print(f"\n数据库统计:")
    print(f"  总论文数: {stats['total_papers']}")
    print(f"  最近7天新增: {stats['recent_7days']}")
    print(f"  按状态: {stats['by_status']}")
    
    # 抓取新论文
    print("\n开始抓取最新论文...")
    papers = crawler.fetch_recent_papers(max_results=50, days_back=7)
    print(f"新抓取论文: {len(papers)} 篇")
    
    # 批量分析
    print("\n开始自动分析论文...")
    analyzer.batch_analyze(crawler, limit=30)
    
    # 显示高价值论文
    print("\n" + "=" * 80)
    print("高价值论文推荐（高预期收益 + 有代码）:")
    print("=" * 80)
    
    high_value = crawler.search_papers("", status="analyzed")
    high_value = [p for p in high_value 
                  if p.get('expected_benefit') == 'High' 
                  and p.get('code_available')]
    
    for i, paper in enumerate(high_value[:5], 1):
        print(f"\n{i}. {paper['title']}")
        print(f"   arXiv: {paper['arxiv_id']}")
        print(f"   可集成: {paper['integration_potential']}")
        print(f"   难度: {paper['implementation_difficulty']}")
        print(f"   日期: {paper['published_date']}")
    
    print("\n" + "=" * 80)
    print("操作完成！")
    print("=" * 80)
    print("\n下一步:")
    print("  1. 查看论文详情: python research_cli.py view <arxiv_id>")
    print("  2. 标记实现状态: python research_cli.py status <arxiv_id> implementing")
    print("  3. 导出论文列表: python research_cli.py export")


if __name__ == "__main__":
    main()
