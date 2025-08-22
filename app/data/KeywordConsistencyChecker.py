__all__ = ['KeywordConsistencyChecker']
# Debug và tối ưu pipeline cho keyword consistency
import json
import logging
from typing import Dict, List, Set, Tuple
from collections import Counter, defaultdict
import difflib

class KeywordConsistencyChecker:
    """
    Tool để debug và tối ưu pipeline đảm bảo từ khóa sinh ra 
    khi train và query luôn đồng bộ
    """
    
    def __init__(self, db_manager, normalizer):
        self.db_manager = db_manager
        self.normalizer = normalizer
        self.logger = logging.getLogger(__name__)
        
    def debug_keyword_generation(self, test_addresses: List[str]) -> Dict:
        """
        Debug quá trình sinh từ khóa cho danh sách địa chỉ test
        """
        debug_results = {
            'test_cases': [],
            'config_used': self.normalizer.get_config(),
            'statistics': {},
            'issues_found': []
        }
        
        for address in test_addresses:
            # Trace toàn bộ quá trình
            case_debug = self._trace_keyword_generation(address)
            debug_results['test_cases'].append(case_debug)
            
        # Phân tích thống kê
        debug_results['statistics'] = self._analyze_keyword_stats(debug_results['test_cases'])
        
        # Tìm các vấn đề
        debug_results['issues_found'] = self._find_consistency_issues(debug_results['test_cases'])
        
        return debug_results
    
    def _trace_keyword_generation(self, address: str) -> Dict:
        """
        Trace chi tiết quá trình sinh từ khóa cho một địa chỉ
        """
        trace = {
            'original_address': address,
            'steps': {},
            'final_keywords': [],
            'warnings': []
        }
        
        try:
            # Step 1: Normalize text
            normalized = self.normalizer.normalize_text(address)
            trace['steps']['1_normalized'] = {
                'input': address,
                'output': normalized,
                'changes': self._get_text_changes(address, normalized)
            }
            
            # Step 2: Extract words
            words = normalized.split()
            trace['steps']['2_words'] = {
                'input': normalized,
                'output': words,
                'count': len(words)
            }
            
            # Step 3: Apply config parameters
            config = self.normalizer.get_config()
            stopwords = set(config.get("stopwords", []))
            min_len = config.get("min_keyword_length", 3)
            ngram_range = config.get("ngram_range", [2, 3])
            substring_length = config.get("substring_length", [4, 8])
            
            trace['steps']['3_config'] = {
                'stopwords_count': len(stopwords),
                'min_length': min_len,
                'ngram_range': ngram_range,
                'substring_range': substring_length
            }
            
            # Step 4: Generate keywords với detail
            keywords_detail = self._generate_keywords_with_detail(
                words, stopwords, min_len, ngram_range, substring_length
            )
            trace['steps']['4_keywords_generation'] = keywords_detail
            
            # Final keywords
            final_keywords = self.normalizer.extract_keywords(address)
            trace['final_keywords'] = final_keywords
            
            # So sánh với implementation thực tế
            if set(final_keywords) != set(keywords_detail['all_keywords']):
                trace['warnings'].append("Inconsistency between traced and actual keywords!")
                
        except Exception as e:
            trace['error'] = str(e)
            self.logger.error(f"Error tracing keyword generation for '{address}': {e}")
            
        return trace
    
    def _generate_keywords_with_detail(self, words: List[str], stopwords: Set[str], 
                                     min_len: int, ngram_range: List[int], 
                                     substring_length: List[int]) -> Dict:
        """
        Sinh từ khóa với detail từng bước
        """
        detail = {
            'single_words': [],
            'joined_words': [],
            'ngrams': [],
            'substrings': [],
            'filtered_out': [],
            'all_keywords': []
        }
        
        keywords = set()
        
        # Single words
        for word in words:
            if word and len(word) >= min_len and word not in stopwords:
                keywords.add(word)
                detail['single_words'].append(word)
            elif word:
                detail['filtered_out'].append(f"single_word:{word} (len={len(word)}, stopword={word in stopwords})")
        
        # Joined words
        if len(words) > 1:
            joined = ''.join(words)
            if len(joined) >= min_len:
                keywords.add(joined)
                detail['joined_words'].append(joined)
            
            # Reversed joined
            rev_joined = ''.join(reversed(words))
            if len(rev_joined) >= min_len and rev_joined != joined:
                keywords.add(rev_joined)
                detail['joined_words'].append(f"{rev_joined} (reversed)")
        
        # N-grams
        for n in ngram_range:
            for i in range(len(words) - n + 1):
                ngram = ' '.join(words[i:i+n])
                ngram_joined = ngram.replace(' ', '')
                
                if len(ngram) >= min_len and ngram not in stopwords:
                    keywords.add(ngram)
                    detail['ngrams'].append(f"{ngram} ({n}-gram)")
                    
                if len(ngram_joined) >= min_len and ngram_joined not in stopwords:
                    keywords.add(ngram_joined)
                    detail['ngrams'].append(f"{ngram_joined} ({n}-gram joined)")
        
        # Substrings
        if len(words) > 0:
            joined = ''.join(words)
            min_sub, max_sub = substring_length[0], substring_length[1]
            substring_count = 0
            for i in range(len(joined)):
                for j in range(i+min_sub, min(len(joined)+1, i+max_sub+1)):
                    sub = joined[i:j]
                    if len(sub) >= min_sub and sub not in stopwords:
                        keywords.add(sub)
                        detail['substrings'].append(sub)
                        substring_count += 1
                        if substring_count > 50:  # Limit để tránh quá nhiều
                            detail['substrings'].append("... (truncated)")
                            break
                if substring_count > 50:
                    break
        
        detail['all_keywords'] = list(keywords)
        detail['total_count'] = len(keywords)
        
        return detail
    
    def _get_text_changes(self, original: str, normalized: str) -> List[str]:
        """
        Lấy danh sách thay đổi khi normalize text
        """
        changes = []
        if original.lower() != normalized:
            changes.append("Case changed")
        if len(original) != len(normalized):
            changes.append(f"Length changed: {len(original)} -> {len(normalized)}")
        
        # Check for accent removal
        import unicodedata
        no_accent = unicodedata.normalize('NFKD', original.lower()).encode('ASCII', 'ignore').decode('utf-8')
        if no_accent != original.lower():
            changes.append("Accents removed")
            
        return changes
    
    def _analyze_keyword_stats(self, test_cases: List[Dict]) -> Dict:
        """
        Phân tích thống kê từ các test cases
        """
        stats = {
            'total_cases': len(test_cases),
            'avg_keywords_per_address': 0,
            'keyword_length_distribution': Counter(),
            'most_common_keywords': Counter(),
            'keyword_types_distribution': {
                'single_words': 0,
                'joined_words': 0,
                'ngrams': 0,
                'substrings': 0
            },
            'filtered_out_reasons': Counter()
        }
        
        total_keywords = 0
        
        for case in test_cases:
            if 'error' in case:
                continue
                
            keywords = case['final_keywords']
            total_keywords += len(keywords)
            
            # Keyword length distribution
            for keyword in keywords:
                stats['keyword_length_distribution'][len(keyword)] += 1
                stats['most_common_keywords'][keyword] += 1
            
            # Keyword types từ steps
            if '4_keywords_generation' in case['steps']:
                gen_detail = case['steps']['4_keywords_generation']
                stats['keyword_types_distribution']['single_words'] += len(gen_detail.get('single_words', []))
                stats['keyword_types_distribution']['joined_words'] += len(gen_detail.get('joined_words', []))
                stats['keyword_types_distribution']['ngrams'] += len(gen_detail.get('ngrams', []))
                stats['keyword_types_distribution']['substrings'] += len(gen_detail.get('substrings', []))
                
                # Filtered out reasons
                for filtered in gen_detail.get('filtered_out', []):
                    reason = filtered.split('(')[1].split(')')[0] if '(' in filtered else 'unknown'
                    stats['filtered_out_reasons'][reason] += 1
        
        if len(test_cases) > 0:
            stats['avg_keywords_per_address'] = total_keywords / len(test_cases)
            
        return stats
    
    def _find_consistency_issues(self, test_cases: List[Dict]) -> List[Dict]:
        """
        Tìm các vấn đề về consistency
        """
        issues = []
        
        for case in test_cases:
            if 'error' in case:
                issues.append({
                    'type': 'generation_error',
                    'address': case['original_address'],
                    'error': case['error']
                })
                continue
            
            # Check warnings
            if case['warnings']:
                for warning in case['warnings']:
                    issues.append({
                        'type': 'trace_inconsistency',
                        'address': case['original_address'],
                        'warning': warning
                    })
            
            # Check for potential issues
            keywords = case['final_keywords']
            
            # Too few keywords
            if len(keywords) < 2:
                issues.append({
                    'type': 'too_few_keywords',
                    'address': case['original_address'],
                    'keyword_count': len(keywords)
                })
            
            # Too many keywords (có thể gây noise)
            if len(keywords) > 50:
                issues.append({
                    'type': 'too_many_keywords',
                    'address': case['original_address'],
                    'keyword_count': len(keywords)
                })
            
            # Very short keywords (có thể gây false positive)
            short_keywords = [k for k in keywords if len(k) < 3]
            if len(short_keywords) > len(keywords) * 0.3:
                issues.append({
                    'type': 'too_many_short_keywords',
                    'address': case['original_address'],
                    'short_keywords': short_keywords
                })
        
        return issues

    def compare_train_vs_query_keywords(self, sample_addresses: List[str]) -> Dict:
        """
        So sánh từ khóa sinh ra khi train vs khi query
        """
        comparison = {
            'matches': [],
            'mismatches': [],
            'statistics': {
                'total_tested': len(sample_addresses),
                'perfect_matches': 0,
                'partial_matches': 0,
                'no_matches': 0
            }
        }
        
        for address in sample_addresses:
            # Simulate training keyword generation
            train_keywords = set(self.normalizer.extract_keywords(address))
            
            # Simulate query keyword generation (should be same)
            query_keywords = set(self.normalizer.extract_keywords(address))
            
            match_info = {
                'address': address,
                'train_keywords': list(train_keywords),
                'query_keywords': list(query_keywords),
                'intersection': list(train_keywords.intersection(query_keywords)),
                'train_only': list(train_keywords - query_keywords),
                'query_only': list(query_keywords - train_keywords),
                'match_ratio': len(train_keywords.intersection(query_keywords)) / max(len(train_keywords), len(query_keywords), 1)
            }
            
            if match_info['match_ratio'] == 1.0:
                comparison['matches'].append(match_info)
                comparison['statistics']['perfect_matches'] += 1
            elif match_info['match_ratio'] > 0.5:
                comparison['mismatches'].append(match_info)
                comparison['statistics']['partial_matches'] += 1
            else:
                comparison['mismatches'].append(match_info)
                comparison['statistics']['no_matches'] += 1
        
        return comparison

    def optimize_keyword_config(self, test_addresses: List[str]) -> Dict:
        """
        Tối ưu config cho keyword generation dựa trên test data
        """
        current_config = self.normalizer.get_config()
        optimization_results = {
            'current_config': current_config.copy(),
            'tested_configs': [],
            'recommended_config': {},
            'performance_comparison': {}
        }
        
        # Test các config khác nhau
        test_configs = [
            {'min_keyword_length': 2, 'ngram_range': [2, 3], 'substring_length': [3, 6]},
            {'min_keyword_length': 3, 'ngram_range': [2, 4], 'substring_length': [4, 8]},
            {'min_keyword_length': 4, 'ngram_range': [1, 3], 'substring_length': [5, 10]},
        ]
        
        best_config = current_config.copy()
        best_score = 0
        
        for test_config in test_configs:
            # Backup current config
            original_config = self.normalizer.get_config().copy()
            
            # Apply test config
            self.normalizer.update_config(test_config)
            
            # Evaluate performance
            score = self._evaluate_config_performance(test_addresses)
            
            optimization_results['tested_configs'].append({
                'config': test_config.copy(),
                'score': score
            })
            
            if score > best_score:
                best_score = score
                best_config = test_config.copy()
            
            # Restore original config
            self.normalizer.update_config(original_config)
        
        optimization_results['recommended_config'] = best_config
        optimization_results['performance_comparison'] = {
            'current_score': self._evaluate_config_performance(test_addresses),
            'best_score': best_score,
            'improvement': best_score - self._evaluate_config_performance(test_addresses)
        }
        
        return optimization_results
    
    def _evaluate_config_performance(self, test_addresses: List[str]) -> float:
        """
        Đánh giá performance của config hiện tại
        Criteria: keyword diversity, không quá nhiều/ít, quality
        """
        total_score = 0
        
        for address in test_addresses:
            try:
                keywords = self.normalizer.extract_keywords(address)
                
                # Score based on keyword count (optimal range: 5-20)
                count_score = 0
                if 5 <= len(keywords) <= 20:
                    count_score = 10
                elif 3 <= len(keywords) <= 25:
                    count_score = 7
                else:
                    count_score = 3
                
                # Score based on keyword diversity
                avg_length = sum(len(k) for k in keywords) / max(len(keywords), 1)
                length_score = min(10, avg_length)  # Prefer longer keywords
                
                # Score based on uniqueness
                unique_ratio = len(set(keywords)) / max(len(keywords), 1)
                unique_score = unique_ratio * 10
                
                address_score = (count_score + length_score + unique_score) / 3
                total_score += address_score
                
            except Exception:
                continue
        
        return total_score / max(len(test_addresses), 1)

    def generate_debug_report(self, test_addresses: List[str]) -> str:
        """
        Tạo báo cáo debug chi tiết
        """
        debug_results = self.debug_keyword_generation(test_addresses)
        comparison_results = self.compare_train_vs_query_keywords(test_addresses)
        
        report = []
        report.append("=== KEYWORD CONSISTENCY DEBUG REPORT ===\n")
        
        # Config info
        report.append("1. CURRENT CONFIG:")
        report.append(json.dumps(debug_results['config_used'], indent=2, ensure_ascii=False))
        report.append("")
        
        # Statistics
        report.append("2. KEYWORD GENERATION STATISTICS:")
        stats = debug_results['statistics']
        report.append(f"   - Total test cases: {stats['total_cases']}")
        report.append(f"   - Average keywords per address: {stats['avg_keywords_per_address']:.2f}")
        report.append(f"   - Most common keywords: {dict(stats['most_common_keywords'].most_common(10))}")
        report.append("")
        
        # Issues found
        report.append("3. ISSUES FOUND:")
        if debug_results['issues_found']:
            for issue in debug_results['issues_found']:
                report.append(f"   - {issue['type']}: {issue}")
        else:
            report.append("   No issues found!")
        report.append("")
        
        # Train vs Query consistency
        report.append("4. TRAIN vs QUERY CONSISTENCY:")
        comp_stats = comparison_results['statistics']
        report.append(f"   - Perfect matches: {comp_stats['perfect_matches']}/{comp_stats['total_tested']}")
        report.append(f"   - Partial matches: {comp_stats['partial_matches']}/{comp_stats['total_tested']}")
        report.append(f"   - No matches: {comp_stats['no_matches']}/{comp_stats['total_tested']}")
        
        if comparison_results['mismatches']:
            report.append("   - Sample mismatches:")
            for mismatch in comparison_results['mismatches'][:3]:
                report.append(f"     Address: {mismatch['address']}")
                report.append(f"     Match ratio: {mismatch['match_ratio']:.2f}")
                if mismatch['train_only']:
                    report.append(f"     Train only: {mismatch['train_only']}")
                if mismatch['query_only']:
                    report.append(f"     Query only: {mismatch['query_only']}")
        report.append("")
        
        # Detailed examples
        report.append("5. DETAILED EXAMPLES:")
        for i, case in enumerate(debug_results['test_cases'][:3]):
            report.append(f"   Example {i+1}: {case['original_address']}")
            if 'error' not in case:
                report.append(f"   - Normalized: {case['steps']['1_normalized']['output']}")
                report.append(f"   - Final keywords ({len(case['final_keywords'])}): {case['final_keywords']}")
                if case['warnings']:
                    report.append(f"   - Warnings: {case['warnings']}")
            report.append("")
        
        return "\n".join(report)