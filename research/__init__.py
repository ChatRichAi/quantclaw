"""
QuantClaw Research Module
学术论文增强的量化研究系统
"""

from .arxiv_crawler import ArxivPaperCrawler, PaperAnalyzer, ResearchPaper
from .advanced_features import (
    AdvancedResearchFeatures, 
    EnhancedPerceptionLayer
)
from .ab_testing_framework import (
    PaperValidationFramework,
    MethodComparisonResult
)

__version__ = "1.0.0"
__all__ = [
    'ArxivPaperCrawler',
    'PaperAnalyzer', 
    'ResearchPaper',
    'AdvancedResearchFeatures',
    'EnhancedPerceptionLayer',
    'PaperValidationFramework',
    'MethodComparisonResult'
]
