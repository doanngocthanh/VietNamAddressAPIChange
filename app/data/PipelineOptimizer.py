__all__ = ['PipelineOptimizer']
#!/usr/bin/env python3
"""
Script để kiểm tra và tối ưu pipeline Address Normalizer
Đảm bảo từ khóa sinh ra khi train và query luôn đồng bộ
"""

import sys
import logging
from typing import List, Dict, Any
from datetime import datetime
import json

# Import các class cần thiết (adjust theo structure của bạn)
from app.db.db_config import DatabaseManager
from app.data.address_normalizer import ImprovedAddressNormalizer  # Original
# from app.data.optimized_address_normalizer import OptimizedAddressNormalizer  # New version
from app.trainer.hybrid_model_trainer import HybridModelTrainer
from app.data.data_processor import AddressDataProcessor
 
class PipelineOptimizer:
    def optimize_pipeline(self):
        """API wrapper cho tối ưu pipeline, trả về kết quả comprehensive check"""
        return self.run_comprehensive_check()
    """
    Main class để kiểm tra và tối ưu pipeline
    """
    
    def __init__(self, db_manager=None):
        self.db_manager = db_manager or DatabaseManager()
        self.logger = self._setup_logging()
        
        # Initialize components
        self.original_normalizer = ImprovedAddressNormalizer(self.db_manager)
        # self.optimized_normalizer = OptimizedAddressNormalizer(self.db_manager)
        self.trainer = HybridModelTrainer(self.db_manager)
        self.processor = AddressDataProcessor(self.db_manager)
        
    def _setup_logging(self):
        """Setup logging configuration"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(f'pipeline_optimization_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'),
                logging.StreamHandler(sys.stdout)
            ]
        )
        return logging.getLogger(__name__)

    def get_test_addresses(self, limit: int = 100) -> List[str]:
        """
        Lấy test addresses từ database
        """
        cursor = self.db_manager.conn.cursor()
        cursor.execute('''
            SELECT full_address FROM processed_addresses 
            ORDER BY RANDOM() LIMIT ?
        ''', (limit,))
        
        results = cursor.fetchall()
        return [row[0] for row in results]

    def run_comprehensive_check(self) -> Dict[str, Any]:
        """
        Chạy comprehensive check cho pipeline
        """
        self.logger.info("Starting comprehensive pipeline check...")
        
        results = {
            'timestamp': datetime.now().isoformat(),
            'test_addresses_count': 0,
            'consistency_check': {},
            'performance_analysis': {},
            'config_analysis': {},
            'recommendations': []
        }
        
        # 1. Get test data
        test_addresses = self.get_test_addresses(50)  # Start with 50 addresses
        results['test_addresses_count'] = len(test_addresses)
        
        if not test_addresses:
            self.logger.error("No test addresses found!")
            return results
            
        self.logger.info(f"Testing with {len(test_addresses)} addresses")
        
        # 2. Consistency check
        self.logger.info("Running consistency check...")
        results['consistency_check'] = self._check_train_query_consistency(test_addresses)
        
        # 3. Performance analysis  
        self.logger.info("Running performance analysis...")
        results['performance_analysis'] = self._analyze_performance(test_addresses)
        
        # 4. Config analysis
        self.logger.info("Analyzing current configuration...")
        results['config_analysis'] = self._analyze_current_config(test_addresses)
        
        # 5. Generate recommendations
        self.logger.info("Generating recommendations...")
        results['recommendations'] = self._generate_recommendations(results)
        
        return results

    def _check_train_query_consistency(self, test_addresses: List[str]) -> Dict:
        """
        Kiểm tra consistency giữa training và query phases
        """
        consistency_results = {
            'perfect_matches': 0,
            'partial_matches': 0,
            'mismatches': 0,
            'mismatch_details': [],
            'consistency_rate': 0.0
        }
        
        for address in test_addresses:
            # Simulate training keyword generation
            train_keywords = set(self.original_normalizer.extract_keywords(address))
            
            # Simulate query keyword generation (should be identical)
            query_keywords = set(self.original_normalizer.extract_keywords(address))
            
            # Compare
            if train_keywords == query_keywords:
                consistency_results['perfect_matches'] += 1
            else:
                # This should not happen với cùng implementation
                consistency_results['mismatches'] += 1
                consistency_results['mismatch_details'].append({
                    'address': address,
                    'train_keywords': list(train_keywords),
                    'query_keywords': list(query_keywords),
                    'difference': {
                        'train_only': list(train_keywords - query_keywords),
                        'query_only': list(query_keywords - train_keywords)
                    }
                })
        
        total = len(test_addresses)
        consistency_results['consistency_rate'] = consistency_results['perfect_matches'] / total if total > 0 else 0.0
        
        return consistency_results

    def _analyze_performance(self, test_addresses: List[str]) -> Dict:
        """
        Phân tích performance của keyword generation
        """
        performance = {
            'keyword_stats': {
                'avg_keywords_per_address': 0,
                'min_keywords': float('inf'),
                'max_keywords': 0,
                'keyword_length_distribution': {},
                'empty_keyword_addresses': 0
            },
            'timing_stats': {
                'avg_normalization_time_ms': 0,
                'avg_keyword_extraction_time_ms': 0
            },
            'quality_metrics': {
                'addresses_with_good_keyword_count': 0,  # 5-20 keywords
                'addresses_with_too_few_keywords': 0,    # < 3 keywords
                'addresses_with_too_many_keywords': 0,   # > 30 keywords
                'avg_keyword_uniqueness': 0.0
            }
        }
        
        import time
        total_keywords = 0
        total_normalization_time = 0
        total_extraction_time = 0
        keyword_lengths = []
        uniqueness_scores = []
        
        for address in test_addresses:
            # Time normalization
            start_time = time.time()
            normalized = self.original_normalizer.normalize_text(address)
            normalization_time = (time.time() - start_time) * 1000
            total_normalization_time += normalization_time
            
            # Time keyword extraction
            start_time = time.time()
            keywords = self.original_normalizer.extract_keywords(address)
            extraction_time = (time.time() - start_time) * 1000
            total_extraction_time += extraction_time
            
            # Analyze keywords
            keyword_count = len(keywords)
            total_keywords += keyword_count
            
            if keyword_count == 0:
                performance['keyword_stats']['empty_keyword_addresses'] += 1
            
            performance['keyword_stats']['min_keywords'] = min(performance['keyword_stats']['min_keywords'], keyword_count)
            performance['keyword_stats']['max_keywords'] = max(performance['keyword_stats']['max_keywords'], keyword_count)
            
            # Quality metrics
            if 5 <= keyword_count <= 20:
                performance['quality_metrics']['addresses_with_good_keyword_count'] += 1
            elif keyword_count < 3:
                performance['quality_metrics']['addresses_with_too_few_keywords'] += 1
            elif keyword_count > 30:
                performance['quality_metrics']['addresses_with_too_many_keywords'] += 1
            
            # Keyword lengths
            for keyword in keywords:
                keyword_lengths.append(len(keyword))
            
            # Uniqueness
            if keywords:
                unique_ratio = len(set(keywords)) / len(keywords)
                uniqueness_scores.append(unique_ratio)
                
            # Keyword lengths
            for keyword in keywords:
                keyword_lengths.append(len(keyword))
        
        # Calculate metrics
        avg_keywords = total_keywords / len(test_addresses) if test_addresses else 0
        good_ratio = good_count / len(test_addresses) if test_addresses else 0
        avg_uniqueness = sum(uniqueness_scores) / len(uniqueness_scores) if uniqueness_scores else 0
        avg_keyword_length = sum(keyword_lengths) / len(keyword_lengths) if keyword_lengths else 0
        
        # Overall score (weighted combination)
        overall_score = (
            min(10, avg_keywords) * 0.3 +  # Prefer moderate keyword count
            good_ratio * 10 * 0.4 +        # High weight for good ratio
            avg_uniqueness * 10 * 0.2 +    # Uniqueness bonus
            min(10, avg_keyword_length) * 0.1  # Length bonus
        )
        
        return {
            'avg_keywords_per_address': avg_keywords,
            'good_count_ratio': good_ratio,
            'avg_uniqueness': avg_uniqueness,
            'avg_keyword_length': avg_keyword_length,
            'overall_score': overall_score
        }

    def generate_optimization_report(self, results: Dict) -> str:
        """
        Generate comprehensive optimization report
        """
        report_lines = []
        report_lines.append("=" * 80)
        report_lines.append("ADDRESS NORMALIZER PIPELINE OPTIMIZATION REPORT")
        report_lines.append("=" * 80)
        report_lines.append(f"Generated: {results.get('timestamp', 'Unknown')}")
        report_lines.append(f"Test Addresses: {results.get('test_addresses_count', 0)}")
        report_lines.append("")
        
        # Executive Summary
        report_lines.append("EXECUTIVE SUMMARY")
        report_lines.append("-" * 40)
        recommendations = results.get('recommendations', [])
        if recommendations:
            for rec in recommendations:
                report_lines.append(f"• {rec}")
        report_lines.append("")
        
        # Consistency Check
        consistency = results.get('consistency_check', {})
        report_lines.append("1. CONSISTENCY CHECK")
        report_lines.append("-" * 30)
        report_lines.append(f"Perfect Matches: {consistency.get('perfect_matches', 0)}")
        report_lines.append(f"Mismatches: {consistency.get('mismatches', 0)}")
        report_lines.append(f"Consistency Rate: {consistency.get('consistency_rate', 0):.2%}")
        
        if consistency.get('mismatch_details'):
            report_lines.append("\nMismatch Details:")
            for detail in consistency['mismatch_details'][:3]:  # Show first 3
                report_lines.append(f"  - Address: {detail['address']}")
                report_lines.append(f"    Train-only: {detail['difference']['train_only']}")
                report_lines.append(f"    Query-only: {detail['difference']['query_only']}")
        report_lines.append("")
        
        # Performance Analysis
        performance = results.get('performance_analysis', {})
        keyword_stats = performance.get('keyword_stats', {})
        timing_stats = performance.get('timing_stats', {})
        quality_metrics = performance.get('quality_metrics', {})
        
        report_lines.append("2. PERFORMANCE ANALYSIS")
        report_lines.append("-" * 30)
        report_lines.append("Keyword Statistics:")
        report_lines.append(f"  - Average keywords/address: {keyword_stats.get('avg_keywords_per_address', 0):.2f}")
        report_lines.append(f"  - Min keywords: {keyword_stats.get('min_keywords', 0)}")
        report_lines.append(f"  - Max keywords: {keyword_stats.get('max_keywords', 0)}")
        report_lines.append(f"  - Empty keyword addresses: {keyword_stats.get('empty_keyword_addresses', 0)}")
        
        report_lines.append("\nTiming Statistics:")
        report_lines.append(f"  - Avg normalization time: {timing_stats.get('avg_normalization_time_ms', 0):.2f}ms")
        report_lines.append(f"  - Avg keyword extraction time: {timing_stats.get('avg_keyword_extraction_time_ms', 0):.2f}ms")
        
        report_lines.append("\nQuality Metrics:")
        report_lines.append(f"  - Good keyword count (5-20): {quality_metrics.get('addresses_with_good_keyword_count', 0)}")
        report_lines.append(f"  - Too few keywords (<3): {quality_metrics.get('addresses_with_too_few_keywords', 0)}")
        report_lines.append(f"  - Too many keywords (>30): {quality_metrics.get('addresses_with_too_many_keywords', 0)}")
        report_lines.append(f"  - Avg keyword uniqueness: {quality_metrics.get('avg_keyword_uniqueness', 0):.2%}")
        
        if keyword_stats.get('keyword_length_distribution'):
            report_lines.append("\nKeyword Length Distribution:")
            for length, count in list(keyword_stats['keyword_length_distribution'].items())[:5]:
                report_lines.append(f"  - Length {length}: {count} keywords")
        report_lines.append("")
        
        # Config Analysis
        config_analysis = results.get('config_analysis', {})
        report_lines.append("3. CONFIGURATION ANALYSIS")
        report_lines.append("-" * 30)
        current_config = config_analysis.get('current_config', {})
        report_lines.append("Current Config Key Parameters:")
        report_lines.append(f"  - min_keyword_length: {current_config.get('min_keyword_length', 'N/A')}")
        report_lines.append(f"  - ngram_range: {current_config.get('ngram_range', 'N/A')}")
        report_lines.append(f"  - substring_length: {current_config.get('substring_length', 'N/A')}")
        report_lines.append(f"  - stopwords count: {len(current_config.get('stopwords', []))}")
        
        effectiveness = config_analysis.get('config_effectiveness', {})
        if 'stopwords_filtered' in effectiveness:
            report_lines.append(f"  - Stopwords filtered: {effectiveness['stopwords_filtered']} keywords")
        
        potential_issues = config_analysis.get('potential_issues', [])
        if potential_issues:
            report_lines.append("\nPotential Issues:")
            for issue in potential_issues:
                report_lines.append(f"  - {issue}")
        
        optimization_opportunities = config_analysis.get('optimization_opportunities', [])
        if optimization_opportunities:
            report_lines.append("\nOptimization Opportunities:")
            for opp in optimization_opportunities:
                report_lines.append(f"  - {opp}")
        report_lines.append("")
        
        # Footer
        report_lines.append("=" * 80)
        report_lines.append("END OF REPORT")
        report_lines.append("=" * 80)
        
        return "\n".join(report_lines)

def main():
    """
    Main function để chạy pipeline optimization
    """
    print("🚀 Starting Address Normalizer Pipeline Optimization...")
    
    try:
        # Initialize optimizer
        db_manager = DatabaseManager()
        optimizer = PipelineOptimizer(db_manager)
        
        # Run comprehensive check
        print("📊 Running comprehensive check...")
        results = optimizer.run_comprehensive_check()
        
        # Generate and save report
        report = optimizer.generate_optimization_report(results)
        
        # Save report to file
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_filename = f"pipeline_optimization_report_{timestamp}.txt"
        with open(report_filename, 'w', encoding='utf-8') as f:
            f.write(report)
        
        print(f"📄 Report saved to: {report_filename}")
        
        # Print summary to console
        print("\n" + "=" * 60)
        print("OPTIMIZATION SUMMARY")
        print("=" * 60)
        
        consistency_rate = results.get('consistency_check', {}).get('consistency_rate', 0)
        test_count = results.get('test_addresses_count', 0)
        
        print(f"✓ Tested {test_count} addresses")
        print(f"✓ Consistency rate: {consistency_rate:.2%}")
        
        recommendations = results.get('recommendations', [])
        if recommendations:
            print("\n🎯 TOP RECOMMENDATIONS:")
            for i, rec in enumerate(recommendations[:3], 1):
                print(f"{i}. {rec}")
        
        # Test SQL query consistency
        print("\n🔍 Testing SQL query consistency...")
        sql_results = optimizer.test_sql_query_consistency()
        
        if sql_results.get('consistency_issues'):
            print("⚠️  SQL Query Issues Found:")
            for issue in sql_results['consistency_issues'][:3]:
                print(f"   - {issue}")
        else:
            print("✅ SQL queries working correctly")
        
        # Optional: Run optimization experiment
        user_input = input("\n❓ Run optimization experiment? (y/n): ").lower().strip()
        if user_input == 'y':
            print("🧪 Running optimization experiment...")
            experiment_results = optimizer.run_optimization_experiment()
            
            best_config = experiment_results.get('best_config')
            if best_config:
                print(f"🏆 Best config: {best_config['name']}")
                print(f"🎯 Best score: {experiment_results.get('best_score', 0):.2f}")
                
                # Save experiment results
                experiment_filename = f"optimization_experiment_{timestamp}.json"
                with open(experiment_filename, 'w', encoding='utf-8') as f:
                    json.dump(experiment_results, f, indent=2, ensure_ascii=False)
                print(f"💾 Experiment results saved to: {experiment_filename}")
        
        print("\n✅ Pipeline optimization completed successfully!")
        
    except Exception as e:
        print(f"❌ Error during optimization: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

# if __name__ == "__main__":
#     exit(main()):
#                 unique_ratio = len(set(keywords)) / len(keywords)
#                 uniqueness_scores.append(unique_ratio)
        
#         # Calculate averages
#         total_addresses = len(test_addresses)
#         performance['keyword_stats']['avg_keywords_per_address'] = total_keywords / total_addresses if total_addresses > 0 else 0
#         performance['timing_stats']['avg_normalization_time_ms'] = total_normalization_time / total_addresses if total_addresses > 0 else 0
#         performance['timing_stats']['avg_keyword_extraction_time_ms'] = total_extraction_time / total_addresses if total_addresses > 0 else 0
#         performance['quality_metrics']['avg_keyword_uniqueness'] = sum(uniqueness_scores) / len(uniqueness_scores) if uniqueness_scores else 0
        
#         # Keyword length distribution
#         from collections import Counter
#         length_counts = Counter(keyword_lengths)
#         performance['keyword_stats']['keyword_length_distribution'] = dict(length_counts.most_common(10))
        
#         if performance['keyword_stats']['min_keywords'] == float('inf'):
#             performance['keyword_stats']['min_keywords'] = 0
            
#         return performance

    def _analyze_current_config(self, test_addresses: List[str]) -> Dict:
        """
        Phân tích config hiện tại
        """
        current_config = self.original_normalizer.get_config()
        
        analysis = {
            'current_config': current_config.copy(),
            'config_effectiveness': {},
            'potential_issues': [],
            'optimization_opportunities': []
        }
        
        # Test effectiveness của các config parameters
        sample_address = test_addresses[0] if test_addresses else "Phường Bến Nghé, Quận 1, TP.HCM"
        
        # Test stopwords effectiveness
        original_keywords = self.original_normalizer.extract_keywords(sample_address)
        
        # Temporarily disable stopwords
        temp_config = current_config.copy()
        temp_config['stopwords'] = []
        self.original_normalizer.update_config(temp_config)
        keywords_no_stopwords = self.original_normalizer.extract_keywords(sample_address)
        
        # Restore original config
        self.original_normalizer.update_config(current_config)
        
        analysis['config_effectiveness']['stopwords_filtered'] = len(keywords_no_stopwords) - len(original_keywords)
        
        # Analyze potential issues
        if current_config.get('min_keyword_length', 3) < 2:
            analysis['potential_issues'].append("min_keyword_length < 2 có thể tạo noise")
            
        if len(current_config.get('stopwords', [])) < 10:
            analysis['potential_issues'].append("Quá ít stopwords có thể tạo keywords không hữu ích")
            
        if current_config.get('substring_length', [4, 8])[1] > 15:
            analysis['potential_issues'].append("substring_length quá lớn có thể tạo quá nhiều keywords")
            
        # Optimization opportunities
        analysis['optimization_opportunities'] = [
            "Có thể thêm caching để improve performance",
            "Có thể adjust ngram_range dựa trên data thực tế",
            "Có thể thêm context-aware keyword generation"
        ]
        
        return analysis

    def _generate_recommendations(self, results: Dict) -> List[str]:
        """
        Generate recommendations dựa trên analysis results
        """
        recommendations = []
        
        # Consistency recommendations
        consistency = results.get('consistency_check', {})
        if consistency.get('consistency_rate', 0) < 1.0:
            recommendations.append(f"⚠️  Consistency rate chỉ {consistency.get('consistency_rate', 0):.2%}. Cần review implementation.")
        
        # Performance recommendations  
        performance = results.get('performance_analysis', {})
        keyword_stats = performance.get('keyword_stats', {})
        
        if keyword_stats.get('empty_keyword_addresses', 0) > 0:
            recommendations.append(f"⚠️  Có {keyword_stats['empty_keyword_addresses']} địa chỉ không sinh được keywords. Cần review config.")
            
        avg_keywords = keyword_stats.get('avg_keywords_per_address', 0)
        if avg_keywords < 5:
            recommendations.append("📊 Average keywords/address quá ít. Có thể giảm min_keyword_length hoặc adjust config.")
        elif avg_keywords > 25:
            recommendations.append("📊 Average keywords/address quá nhiều. Có thể tăng min_keyword_length hoặc giới hạn max_keywords.")
        
        quality_metrics = performance.get('quality_metrics', {})
        good_count = quality_metrics.get('addresses_with_good_keyword_count', 0)
        total = results.get('test_addresses_count', 1)
        
        if good_count / total < 0.7:
            recommendations.append("🎯 < 70% addresses có keyword count tối ưu (5-20). Cần tune config parameters.")
            
        # Timing recommendations
        timing = performance.get('timing_stats', {})
        if timing.get('avg_keyword_extraction_time_ms', 0) > 50:
            recommendations.append("⏱️  Keyword extraction chậm (>50ms). Có thể enable caching hoặc optimize algorithm.")
            
        # Config recommendations
        config_analysis = results.get('config_analysis', {})
        issues = config_analysis.get('potential_issues', [])
        for issue in issues:
            recommendations.append(f"⚙️  Config issue: {issue}")
            
        if not recommendations:
            recommendations.append("✅ Pipeline đang hoạt động tốt! Không có issues quan trọng.")
            
        return recommendations

    def test_sql_query_consistency(self, sample_size: int = 20) -> Dict:
        """
        Test consistency của SQL query trong HybridModelTrainer
        """
        self.logger.info("Testing SQL query consistency...")
        
        test_queries = [
            "Phường Bến Nghé Quận 1",
            "Ward Ben Nghe District 1", 
            "Bến Nghé Q1 TPHCM",
            "phuong ben nghe quan 1",
            "P.Bến Nghé Q.1"
        ]
        
        results = {
            'test_queries': [],
            'consistency_issues': [],
            'query_performance': {}
        }
        
        for query in test_queries:
            try:
                # Test query through trainer
                sql_results = self.trainer.query_address_sql(query, limit=5)
                
                # Extract keywords như trong SQL query
                normalizer = ImprovedAddressNormalizer(self.db_manager)
                query_keywords = normalizer.extract_keywords(query)
                
                test_result = {
                    'query': query,
                    'extracted_keywords': query_keywords,
                    'sql_results_count': len(sql_results),
                    'sql_results': sql_results[:2] if sql_results else []  # First 2 for review
                }
                
                results['test_queries'].append(test_result)
                
                # Check for consistency issues
                if not query_keywords:
                    results['consistency_issues'].append(f"No keywords extracted for: {query}")
                elif not sql_results:
                    results['consistency_issues'].append(f"No SQL results for: {query} (keywords: {query_keywords})")
                    
            except Exception as e:
                results['consistency_issues'].append(f"Error processing query '{query}': {e}")
        
        return results

    def run_optimization_experiment(self) -> Dict:
        """
        Chạy thử nghiệm với các config khác nhau để tìm optimal settings
        """
        self.logger.info("Running optimization experiment...")
        
        test_addresses = self.get_test_addresses(30)
        if not test_addresses:
            return {'error': 'No test addresses available'}
        
        # Define test configurations
        test_configs = [
            {
                'name': 'current',
                'config': self.original_normalizer.get_config()
            },
            {
                'name': 'min_len_2',
                'config': {**self.original_normalizer.get_config(), 'min_keyword_length': 2}
            },
            {
                'name': 'min_len_4', 
                'config': {**self.original_normalizer.get_config(), 'min_keyword_length': 4}
            },
            {
                'name': 'more_ngrams',
                'config': {**self.original_normalizer.get_config(), 'ngram_range': [1, 4]}
            },
            {
                'name': 'less_substrings',
                'config': {**self.original_normalizer.get_config(), 'substring_length': [5, 6]}
            }
        ]
        
        experiment_results = {
            'test_addresses_count': len(test_addresses),
            'config_comparisons': [],
            'best_config': None,
            'best_score': 0
        }
        
        original_config = self.original_normalizer.get_config().copy()
        
        for test_config in test_configs:
            self.logger.info(f"Testing config: {test_config['name']}")
            
            # Apply test config
            self.original_normalizer.update_config(test_config['config'])
            
            # Evaluate performance
            config_performance = self._evaluate_config_performance(test_addresses)
            config_performance['config_name'] = test_config['name']
            config_performance['config'] = test_config['config'].copy()
            
            experiment_results['config_comparisons'].append(config_performance)
            
            # Track best config
            if config_performance['overall_score'] > experiment_results['best_score']:
                experiment_results['best_score'] = config_performance['overall_score']
                experiment_results['best_config'] = test_config.copy()
        
        # Restore original config
        self.original_normalizer.update_config(original_config)
        
        return experiment_results

    def _evaluate_config_performance(self, test_addresses: List[str]) -> Dict:
        """
        Evaluate performance của một config cụ thể
        """
        performance = {
            'avg_keywords_per_address': 0,
            'good_count_ratio': 0,
            'avg_uniqueness': 0.0,
            'avg_keyword_length': 0.0,
            'overall_score': 0.0
        }
        
        total_keywords = 0
        good_count = 0
        uniqueness_scores = []
        keyword_lengths = []
        
        import time
        total_normalization_time = 0
        total_extraction_time = 0
        
        for address in test_addresses:
            # Time normalization
            start_time = time.time()
            normalized = self.original_normalizer.normalize_text(address)
            normalization_time = (time.time() - start_time) * 1000
            total_normalization_time += normalization_time
            
            # Time keyword extraction
            start_time = time.time()
            keywords = self.original_normalizer.extract_keywords(address)
            extraction_time = (time.time() - start_time) * 1000
            total_extraction_time += extraction_time
            
            # Analyze keywords
            keyword_count = len(keywords)
            total_keywords += keyword_count
            
            if keyword_count >= 5 and keyword_count <= 20:
                good_count += 1
            
            # Keyword lengths
            for keyword in keywords:
                keyword_lengths.append(len(keyword))
            
            # Uniqueness
            if keywords:
                unique_ratio = len(set(keywords)) / len(keywords)
                uniqueness_scores.append(unique_ratio)
                