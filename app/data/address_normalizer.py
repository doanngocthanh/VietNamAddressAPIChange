#/workspaces/VietNamAddressAPIChange/app/data/address_normalizer.py
import unicodedata
import re
from typing import List, Dict, Optional
import json
import logging


class ImprovedAddressNormalizer:
    """Improved address normalizer với cấu hình lưu trong database"""

    def __init__(self, db_manager=None):
        self.db_manager = db_manager
        self.config = {}
        self.logger = logging.getLogger(__name__)
        if db_manager:
            self._load_config_from_db()
        else:
            self._load_default_config()

    def _load_config_from_db(self):
        """Load configuration from the database."""
        try:
            config_data = self.db_manager.get_config("address_normalizer")
            if config_data:
                self.config = json.loads(config_data)
                self.logger.info("Configuration loaded from database.")
            else:
                self.logger.warning("No configuration found in the database. Using default configuration.")
                self._load_default_config()
        except Exception as e:
            self.logger.error(f"Error loading configuration from database: {e}")
            self._load_default_config()

    def _load_default_config(self):
        """Load the default configuration."""
        self.config = {
            "replace_dict": {},
            "remove_words": [],
            "weightage": {},
            "stopwords": [
                'xa', 'phuong', 'quan', 'huyen', 'thi', 'thanh', 'pho', 'tinh', 'thanhpho', 'tp', 'q', 'p', 'f', 'w', 'x', 'city', 'district', 'ward', 'commune', 'province', 'town', 'street', 'duong', 'hem', 'area', 'khu', 'kdc', 'residential', 'area'
            ],
            "min_keyword_length": 3,
            "ngram_range": [2, 3],
            "substring_length": [4, 8]
        }
        self.logger.info("Default configuration loaded.")

    def normalize_text(self, text: str) -> str:
        """Normalize the input text by applying transformations such as lowercasing, removing accents, and replacing special characters."""
        try:
            # Lowercase the text
            normalized_text = text.lower()

            # Remove accents
            normalized_text = unicodedata.normalize('NFKD', normalized_text).encode('ASCII', 'ignore').decode('utf-8')

            # Replace special characters using the replace_dict
            for key, value in self.config["replace_dict"].items():
                normalized_text = re.sub(key, value, normalized_text)

            # Remove unwanted words
            for word in self.config["remove_words"]:
                normalized_text = re.sub(r'\b' + re.escape(word) + r'\b', '', normalized_text)

            # Remove extra spaces
            normalized_text = re.sub(r'\s+', ' ', normalized_text).strip()

            return normalized_text
        except Exception as e:
            self.logger.error(f"Error normalizing text '{text}': {e}")
            return text

    def extract_keywords(self, address: str) -> List[str]:
        """Extract keywords from the address, including n-grams, joined words, and substrings for robust matching. All params (stopwords, min length, ngram, substring) lấy từ config."""
        keywords = set()
        stopwords = set(self.config.get("stopwords", []))
        min_len = self.config.get("min_keyword_length", 3)
        ngram_range = self.config.get("ngram_range", [2, 3])
        substring_length = self.config.get("substring_length", [4, 8])
        try:
            normalized_address = self.normalize_text(address)
            words = normalized_address.split()
            # Add single words
            for word in words:
                if word and len(word) >= min_len and word not in stopwords:
                    keywords.add(word)
            # Add joined words (e.g. badinh)
            if len(words) > 1:
                joined = ''.join(words)
                if len(joined) >= min_len:
                    keywords.add(joined)
                # Add reversed joined
                rev_joined = ''.join(reversed(words))
                if len(rev_joined) >= min_len:
                    keywords.add(rev_joined)
            # Add n-grams
            for n in ngram_range:
                for i in range(len(words) - n + 1):
                    ngram = ' '.join(words[i:i+n])
                    ngram_joined = ngram.replace(' ', '')
                    if len(ngram) >= min_len and ngram not in stopwords:
                        keywords.add(ngram)
                    if len(ngram_joined) >= min_len and ngram_joined not in stopwords:
                        keywords.add(ngram_joined)
            # Add all substrings of joined word
            if len(words) > 0:
                joined = ''.join(words)
                min_sub, max_sub = substring_length[0], substring_length[1]
                for i in range(len(joined)):
                    for j in range(i+min_sub, min(len(joined)+1, i+max_sub)):
                        sub = joined[i:j]
                        if len(sub) >= min_sub and sub not in stopwords:
                            keywords.add(sub)
            # Add keywords from config weightage
            for key, weight in self.config.get("weightage", {}).items():
                if weight > 0 and len(key) >= min_len and key not in stopwords:
                    keywords.add(key)
            return list(keywords)
        except Exception as e:
            self.logger.error(f"Error extracting keywords from address '{address}': {e}")
            return list(keywords)

    def generate_address_variations(self, address_or_data) -> List[str]:
        """Generate variations of the address for matching purposes. Accepts either a string or a dict with keys for 1, 2, or 3 levels."""
        variations = []
        try:
            if isinstance(address_or_data, dict):
                # Compose address from available levels
                parts = []
                if address_or_data.get('ten_phuong_xa'):
                    parts.append(address_or_data['ten_phuong_xa'])
                if address_or_data.get('ten_quan_huyen'):
                    parts.append(address_or_data['ten_quan_huyen'])
                if address_or_data.get('ten_tinh'):
                    parts.append(address_or_data['ten_tinh'])
                address = ', '.join(parts)
            else:
                address = str(address_or_data)
            normalized_address = self.normalize_text(address)
            # Generate variations by replacing words with synonyms or related terms
            for word in normalized_address.split():
                if word in self.config["replace_dict"]:
                    variations.append(normalized_address.replace(word, self.config["replace_dict"][word]))
            # Add the normalized address as the first variation
            variations.append(normalized_address)
            # Remove duplicates
            variations = list(set(variations))
        except Exception as e:
            self.logger.error(f"Error generating address variations for '{address_or_data}': {e}")
        return variations

    def update_config(self, new_config: Dict):
        """Update the configuration for the address normalizer."""
        try:
            self.config.update(new_config)
            if self.db_manager:
                self.db_manager.update_config("address_normalizer", json.dumps(self.config))
            self.logger.info("Configuration updated.")
        except Exception as e:
            self.logger.error(f"Error updating configuration: {e}")

    def get_config(self) -> Dict:
        """Get the current configuration."""
        return self.config

    def calculate_simple_similarity(self, address1: str, address2: str) -> float:
        """Calculate simple similarity between two addresses based on common keywords."""
        try:
            # Extract keywords from both addresses
            keywords1 = set(self.extract_keywords(address1))
            keywords2 = set(self.extract_keywords(address2))

            # Calculate the Jaccard similarity coefficient
            if keywords1 and keywords2:
                similarity = len(keywords1.intersection(keywords2)) / len(keywords1.union(keywords2))
                return similarity
        except Exception as e:
            self.logger.error(f"Error calculating similarity between '{address1}' and '{address2}': {e}")
        return 0.0
