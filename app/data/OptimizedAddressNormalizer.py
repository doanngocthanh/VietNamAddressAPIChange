__all__ = ['OptimizedAddressNormalizer']
# Improved Address Normalizer với consistency được tối ưu
import unicodedata
import re
from typing import List, Dict, Optional, Set, Tuple
import json
import logging
import hashlib

class OptimizedAddressNormalizer:
    """
    Address normalizer được tối ưu để đảm bảo consistency 
    giữa training và query phases
    """

    def __init__(self, db_manager=None):
        self.db_manager = db_manager
        self.config = {}
        self.logger = logging.getLogger(__name__)
        
        # Cache để đảm bảo consistency
        self._normalization_cache = {}
        self._keyword_cache = {}
        self._config_hash = None
        
        if db_manager:
            self._load_config_from_db()
        else:
            self._load_default_config()
            
        self._update_config_hash()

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
        """Load optimized default configuration."""
        self.config = {
            "replace_dict": {
                # Chuẩn hóa các từ viết tắt phổ biến
                r'\btp\.?\b': 'thanh pho',
                r'\bthanh pho\b': 'thanh pho',
                r'\bthanhpho\b': 'thanh pho',
                r'\bhcm\b': 'ho chi minh',
                r'\bhn\b': 'ha noi',
                r'\bq\.?\b': 'quan',
                r'\bquan\b': 'quan',
                r'\bp\.?\b': 'phuong',
                r'\bphuong\b': 'phuong',
                r'\bx\.?\b': 'xa',
                r'\bxa\b': 'xa',
                r'\bh\.?\b': 'huyen',
                r'\bhuyen\b': 'huyen',
                r'\btx\.?\b': 'thi xa',
                r'\btt\.?\b': 'thi tran',
                # Loại bỏ các ký tự đặc biệt
                r'[^\w\s]': ' ',
                r'\s+': ' '
            },
            "remove_words": [
                'city', 'district', 'ward', 'commune', 'province', 'town', 
                'street', 'duong', 'hem', 'area', 'khu', 'kdc', 'residential'
            ],
            "stopwords": [
                'va', 'cua', 'tai', 'trong', 'ngoai', 'tren', 'duoi', 'giua',
                'ben', 'gan', 'xa', 'gần', 'khu', 'vuc', 'khu vuc'
            ],
            # Tối ưu parameters
            "min_keyword_length": 3,  # Minimum 3 chars để tránh noise
            "max_keyword_length": 20,  # Maximum để tránh quá dài
            "ngram_range": [2, 3],     # 2-gram và 3-gram
            "substring_length": [4, 8], # Substring 4-8 chars
            "max_keywords_per_address": 30,  # Giới hạn số keywords
            "enable_fuzzy_matching": True,
            "enable_caching": True
        }
        self.logger.info("Optimized default configuration loaded.")

    def _update_config_hash(self):
        """Update config hash for cache invalidation"""
        config_str = json.dumps(self.config, sort_keys=True)
        self._config_hash = hashlib.md5(config_str.encode()).hexdigest()
        # Clear cache khi config thay đổi
        self._normalization_cache.clear()
        self._keyword_cache.clear()

    def normalize_text(self, text: str) -> str:
        """
        Normalize text with caching for consistency
        """
        if not text or not isinstance(text, str):
            return ""
            
        # Check cache
        cache_key = f"{text}_{self._config_hash}"
        if self.config.get("enable_caching", True) and cache_key in self._normalization_cache:
            return self._normalization_cache[cache_key]

        try:
            # Step 1: Lowercase
            normalized_text = text.lower().strip()

            # Step 2: Remove accents (chuẩn hóa Unicode)
            normalized_text = unicodedata.normalize('NFKD', normalized_text)
            normalized_text = normalized_text.encode('ASCII', 'ignore').decode('utf-8')

            # Step 3: Apply replace_dict (theo thứ tự cụ thể -> chung)
            for pattern, replacement in self.config["replace_dict"].items():
                normalized_text = re.sub(pattern, replacement, normalized_text, flags=re.IGNORECASE)

            # Step 4: Remove unwanted words
            for word in self.config["remove_words"]:
                pattern = r'\b' + re.escape(word.lower()) + r'\b'
                normalized_text = re.sub(pattern, '', normalized_text, flags=re.IGNORECASE)

            # Step 5: Clean up spaces
            normalized_text = re.sub(r'\s+', ' ', normalized_text).strip()

            # Cache result
            if self.config.get("enable_caching", True):
                self._normalization_cache[cache_key] = normalized_text
                
            return normalized_text

        except Exception as e:
            self.logger.error(f"Error normalizing text '{text}': {e}")
            return text.lower().strip()

    def extract_keywords(self, address: str, context: str = "default") -> List[str]:
        """
        Extract keywords with improved consistency and context awareness
        """
        if not address or not isinstance(address, str):
            return []

        # Check cache
        cache_key = f"{address}_{context}_{self._config_hash}"
        if self.config.get("enable_caching", True) and cache_key in self._keyword_cache:
            return self._keyword_cache[cache_key]

        try:
            keywords = set()
            normalized_address = self.normalize_text(address)
            
            if not normalized_address:
                return []

            words = normalized_address.split()
            if not words:
                return []

            # Get config parameters
            stopwords = set(self.config.get("stopwords", []))
            min_len = self.config.get("min_keyword_length", 3)
            max_len = self.config.get("max_keyword_length", 20)
            ngram_range = self.config.get("ngram_range", [2, 3])
            substring_length = self.config.get("substring_length", [4, 8])
            max_keywords = self.config.get("max_keywords_per_address", 30)

            # 1. Single words (filtered)
            valid_words = []
            for word in words:
                if (word and 
                    min_len <= len(word) <= max_len and 
                    word not in stopwords and
                    not word.isdigit()):  # Skip pure numbers
                    keywords.add(word)
                    valid_words.append(word)

            # 2. Joined words (chỉ nếu có ít nhất 2 từ hợp lệ)
            if len(valid_words) >= 2:
                joined = ''.join(valid_words)
                if min_len <= len(joined) <= max_len:
                    keywords.add(joined)

            # 3. N-grams (từ valid words)
            for n in ngram_range:
                if n <= len(valid_words):
                    for i in range(len(valid_words) - n + 1):
                        # Space-separated ngram
                        ngram = ' '.join(valid_words[i:i+n])
                        if min_len <= len(ngram) <= max_len:
                            keywords.add(ngram)
                        
                        # Joined ngram
                        ngram_joined = ''.join(valid_words[i:i+n])
                        if min_len <= len(ngram_joined) <= max_len:
                            keywords.add(ngram_joined)

            # 4. Substrings (controlled generation)
            if valid_words:
                joined_valid = ''.join(valid_words)
                min_sub, max_sub = substring_length[0], substring_length[1]
                
                # Giới hạn số lượng substring để tránh explosion
                substring_count = 0
                max_substrings = 20
                
                for i in range(0, len(joined_valid), 2):  # Skip every 2 chars
                    if substring_count >= max_substrings:
                        break
                        
                    for j in range(i + min_sub, min(len(joined_valid) + 1, i + max_sub + 1)):
                        sub = joined_valid[i:j]
                        if (len(sub) >= min_sub and 
                            sub not in stopwords and
                            not sub.isdigit()):
                            keywords.add(sub)
                            substring_count += 1
                            if substring_count >= max_substrings:
                                break

            # 5. Context-specific keywords
            if context == "training":
                # Thêm keywords từ config weightage nếu có
                for key, weight in self.config.get("weightage", {}).items():
                    if (weight > 0 and 
                        min_len <= len(key) <= max_len and 
                        key not in stopwords):
                        keywords.add(key)

            # 6. Quality filtering và ranking
            final_keywords = self._filter_and_rank_keywords(
                list(keywords), normalized_address, max_keywords
            )

            # Cache result
            if self.config.get("enable_caching", True):
                self._keyword_cache[cache_key] = final_keywords
                
            return final_keywords

        except Exception as e:
            self.logger.error(f"Error extracting keywords from address '{address}': {e}")
            return []

    def _filter_and_rank_keywords(self, keywords: List[str], 
                                original_text: str, max_count: int) -> List[str]:
        """
        Filter và rank keywords theo quality score
        """
        if not keywords:
            return []

        # Calculate score for each keyword
        keyword_scores = []
        for keyword in keywords:
            score = self._calculate_keyword_quality_score(keyword, original_text)
            keyword_scores.append((keyword, score))

        # Sort by score (descending) và length (ascending for tie-breaking)
        keyword_scores.sort(key=lambda x: (-x[1], len(x[0])))
        
        # Return top keywords
        return [kw for kw, _ in keyword_scores[:max_count]]

    def _calculate_keyword_quality_score(self, keyword: str, original_text: str) -> float:
        """
        Tính quality score cho keyword
        """
        score = 0.0
        
        # Base score theo length (prefer medium length)
        if 4 <= len(keyword) <= 8:
            score += 5.0
        elif 3 <= len(keyword) <= 12:
            score += 3.0
        else:
            score += 1.0

        # Bonus cho keywords xuất hiện trong original text
        if keyword in original_text.lower():
            score += 3.0

        # Penalty cho keywords quá common hoặc quá rare
        # (có thể customize dựa trên frequency analysis)
        
        # Bonus cho keywords có cấu truc địa chỉ VN
        vn_patterns = ['quan', 'phuong', 'xa', 'tinh', 'thanh pho', 'huyen']
        if any(pattern in keyword for pattern in vn_patterns):
            score += 2.0

        # Penalty cho pure numeric hoặc quá nhiều số
        if keyword.isdigit():
            score -= 2.0
        elif sum(c.isdigit() for c in keyword) > len(keyword) * 0.5:
            score -= 1.0

        return score

    def generate_address_variations(self, address_or_data) -> List[str]:
        """
        Generate variations với consistency improved
        """
        variations = set()  # Use set để tránh duplicate
        
        try:
            # Determine input type và compose address
            if isinstance(address_or_data, dict):
                parts = []
                # Thứ tự chuẩn: xã -> huyện -> tỉnh
                if address_or_data.get('ten_phuong_xa'):
                    parts.append(address_or_data['ten_phuong_xa'])
                if address_or_data.get('ten_quan_huyen'):
                    parts.append(address_or_data['ten_quan_huyen'])
                if address_or_data.get('ten_tinh'):
                    parts.append(address_or_data['ten_tinh'])
                address = ', '.join(parts)
            else:
                address = str(address_or_data)

            if not address:
                return []

            # Original normalized
            normalized_address = self.normalize_text(address)
            variations.add(normalized_address)

            # Generate systematic variations
            words = normalized_address.split()
            
            # 1. Different word orders (for Vietnamese addresses)
            if len(words) >= 2:
                # Reverse order
                variations.add(' '.join(reversed(words)))
                
                # Partial reorders (first-last, middle variations)
                if len(words) >= 3:
                    variations.add(f"{words[-1]} {' '.join(words[:-1])}")
                    variations.add(f"{words[0]} {' '.join(reversed(words[1:]))}")

            # 2. With/without separators
            variations.add(''.join(words))  # No spaces
            if len(words) >= 2:
                variations.add('-'.join(words))  # Dash separated

            # 3. Abbreviation variations
            abbrev_variations = self._generate_abbreviation_variations(normalized_address)
            variations.update(abbrev_variations)

            # 4. Replace using replace_dict
            for pattern, replacement in self.config["replace_dict"].items():
                try:
                    variant = re.sub(pattern, replacement, normalized_address, flags=re.IGNORECASE)
                    if variant != normalized_address:
                        variations.add(variant)
                except re.error:
                    continue

            # Remove empty và duplicates
            final_variations = [v.strip() for v in variations if v and v.strip()]
            return list(set(final_variations))  # Final deduplication

        except Exception as e:
            self.logger.error(f"Error generating address variations for '{address_or_data}': {e}")
            return [str(address_or_data)]

    def _generate_abbreviation_variations(self, normalized_text: str) -> Set[str]:
        """
        Generate abbreviation variations cho Vietnamese addresses
        """
        variations = set()
        
        # Common Vietnamese abbreviations
        abbreviations = {
            'thanh pho': ['tp', 'thanhpho'],
            'ho chi minh': ['hcm'],
            'ha noi': ['hn'],
            'quan': ['q'],
            'phuong': ['p'],
            'xa': ['x'],
            'huyen': ['h'],
            'thi xa': ['tx'],
            'thi tran': ['tt']
        }
        
        text = normalized_text
        for full_form, abbrevs in abbreviations.items():
            if full_form in text:
                for abbrev in abbrevs:
                    variations.add(text.replace(full_form, abbrev))
            
            # Reverse: abbrev -> full form
            for abbrev in abbrevs:
                if abbrev in text:
                    variations.add(text.replace(abbrev, full_form))
        
        return variations

    def calculate_similarity(self, address1: str, address2: str, 
                           method: str = "keyword") -> float:
        """
        Calculate similarity với multiple methods
        """
        try:
            if method == "keyword":
                return self._calculate_keyword_similarity(address1, address2)
            elif method == "fuzzy":
                return self._calculate_fuzzy_similarity(address1, address2)
            elif method == "hybrid":
                keyword_sim = self._calculate_keyword_similarity(address1, address2)
                fuzzy_sim = self._calculate_fuzzy_similarity(address1, address2)
                return (keyword_sim * 0.7) + (fuzzy_sim * 0.3)  # Weighted combination
            else:
                return self._calculate_keyword_similarity(address1, address2)
                
        except Exception as e:
            self.logger.error(f"Error calculating similarity: {e}")
            return 0.0

    def _calculate_keyword_similarity(self, address1: str, address2: str) -> float:
        """
        Calculate similarity based on common keywords
        """
        keywords1 = set(self.extract_keywords(address1))
        keywords2 = set(self.extract_keywords(address2))

        if not keywords1 and not keywords2:
            return 1.0  # Both empty
        if not keywords1 or not keywords2:
            return 0.0  # One empty

        # Jaccard similarity
        intersection = len(keywords1.intersection(keywords2))
        union = len(keywords1.union(keywords2))
        
        return intersection / union if union > 0 else 0.0

    def _calculate_fuzzy_similarity(self, address1: str, address2: str) -> float:
        """
        Calculate fuzzy string similarity
        """
        from difflib import SequenceMatcher
        
        norm1 = self.normalize_text(address1)
        norm2 = self.normalize_text(address2)
        
        return SequenceMatcher(None, norm1, norm2).ratio()

    def update_config(self, new_config: Dict, clear_cache: bool = True):
        """
        Update configuration với cache management
        """
        try:
            old_hash = self._config_hash
            self.config.update(new_config)
            
            # Update config hash
            self._update_config_hash()
            
            # Save to DB if available
            if self.db_manager:
                self.db_manager.update_config("address_normalizer", json.dumps(self.config))
            
            # Clear cache nếu config thay đổi
            if clear_cache and self._config_hash != old_hash:
                self._normalization_cache.clear()
                self._keyword_cache.clear()
                self.logger.info("Cache cleared due to config change")
            
            self.logger.info("Configuration updated successfully")
            
        except Exception as e:
            self.logger.error(f"Error updating configuration: {e}")

    def get_config(self) -> Dict:
        """Get current configuration"""
        return self.config.copy()

    def get_cache_stats(self) -> Dict:
        """Get caching statistics"""
        return {
            'normalization_cache_size': len(self._normalization_cache),
            'keyword_cache_size': len(self._keyword_cache),
            'config_hash': self._config_hash,
            'cache_enabled': self.config.get("enable_caching", True)
        }

    def clear_cache(self):
        """Manually clear all caches"""
        self._normalization_cache.clear()
        self._keyword_cache.clear()
        self.logger.info("All caches cleared manually")

    def validate_consistency(self, test_addresses: List[str]) -> Dict:
        """
        Validate consistency giữa multiple calls
        """
        results = {
            'total_tested': len(test_addresses),
            'consistent_count': 0,
            'inconsistencies': [],
            'cache_hits': 0
        }
        
        for address in test_addresses:
            # Test multiple calls
            call1 = self.extract_keywords(address)
            call2 = self.extract_keywords(address)
            call3 = self.extract_keywords(address)
            
            # Check consistency
            if call1 == call2 == call3:
                results['consistent_count'] += 1
            else:
                results['inconsistencies'].append({
                    'address': address,
                    'call1': call1,
                    'call2': call2, 
                    'call3': call3
                })
        
        results['consistency_rate'] = results['consistent_count'] / results['total_tested'] if results['total_tested'] > 0 else 0.0
        
        return results