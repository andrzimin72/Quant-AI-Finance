# src/nlp_bridge/__init__.py
from .sentiment_parser import MistralSentimentParser
from .quant_bridge import NLPtoQuantNet

__all__ = ["MistralSentimentParser", "NLPtoQuantNet"]