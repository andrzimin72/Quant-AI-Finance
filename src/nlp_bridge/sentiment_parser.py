import torch
import json
import re
import logging
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

logger = logging.getLogger(__name__)

class MistralSentimentParser:
    """
    Uses Mistral Small 24B (4-bit quantized) to parse Central Bank statements 
    into quantitative signals.
    """
    def __init__(self, model_id="mistralai/Mistral-Small-24B-Instruct-2501", device="cuda"):
        self.device = device
        self.model_id = model_id
        self.model = None
        self.tokenizer = None
        self._load_model()

    def _load_model(self):
        logger.info(f"🚀 Loading {self.model_id} in 4-bit mode...")
        try:
            bnb_config = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=torch.float16,
            )
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_id)
            self.model = AutoModelForCausalLM.from_pretrained(
                self.model_id, 
                quantization_config=bnb_config, 
                device_map="auto"
            )
            self.model.eval()
            logger.info("✅ Mistral 24B loaded successfully.")
        except Exception as e:
            logger.warning(f"Could not load Mistral ({e}). Falling back to Mock Parser for testing.")
            self.model = None

    def parse_statement(self, text: str) -> dict:
        """
        Parses text and returns: {"sentiment_score": float, "regime": str}
        """
        if self.model is None:
            return self._mock_parse(text)

        prompt = f"""You are an expert macroeconomic analyst. Analyze the following Central Bank statement.
Output ONLY a valid JSON object with:
1. "sentiment_score": A float between -1.0 (extremely Dovish) and 1.0 (extremely Hawkish).
2. "regime": One of ["Soft Landing", "Stagflation", "Recession", "Overheating"].

Statement: "{text}"
JSON:"""

        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.device)
        with torch.no_grad():
            outputs = self.model.generate(**inputs, max_new_tokens=50, do_sample=False)
        
        response = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
        
        # Extract JSON from response
        try:
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except Exception:
            pass
            
        return {"sentiment_score": 0.0, "regime": "Soft Landing"} # Fallback

    def _mock_parse(self, text: str) -> dict:
        """Deterministic mock for testing the Quant Bridge without a GPU."""
        text_lower = text.lower()
        if "cut" in text_lower or "moderating" in text_lower or "dovish" in text_lower:
            return {"sentiment_score": -0.7, "regime": "Soft Landing"}
        elif "aggressive" in text_lower or "shock" in text_lower or "hawkish" in text_lower:
            return {"sentiment_score": 0.9, "regime": "Stagflation"}
        elif "tight" in text_lower or "restrictive" in text_lower:
            return {"sentiment_score": 0.4, "regime": "Overheating"}
        return {"sentiment_score": 0.0, "regime": "Soft Landing"}