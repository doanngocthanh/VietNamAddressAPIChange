import sqlite3
from app.data.address_normalizer import ImprovedAddressNormalizer
import pickle
import numpy as np
import json
import os
from typing import Dict, List, Optional, Tuple
from sklearn.feature_extraction.text import TfidfVectorizer
import faiss
import logging

class HybridModelTrainer:
    def query_address_sql(self, query: str, limit: int = 5) -> list:
        """
        Truy vấn địa chỉ bằng SQL trực tiếp trên bảng processed_addresses với các điều kiện LIKE cho keywords, normalized_address, v.v.
        Trả về đầy đủ thông tin hành chính, điểm số, normalized query.
        """
        # Khởi tạo normalizer chi tiết
        normalizer = ImprovedAddressNormalizer(self.db_manager)
        # Sinh keywords từ bản có dấu (query gốc)
        query_keywords = normalizer.extract_keywords(query) if hasattr(normalizer, 'extract_keywords') else []
        normalized_query = normalizer.normalize_text(query)
        self.logger.info(f"[QUERY] Raw: '{query}' | Normalized: '{normalized_query}' | Keywords: {query_keywords}")
        results = []
        cursor = self.db_manager.conn.cursor()
        # Tạo điều kiện LIKE cho top 10 keywords
        keyword_conditions = []
        params = []
        for keyword in query_keywords[:10]:
            if len(keyword) >= 2:
                    keyword_conditions.append("keywords LIKE ?")
                    params.append(f"%{keyword}%")
            if keyword_conditions:
                where_clause = " OR ".join(keyword_conditions)
                sql = f"""
                    SELECT 
                        full_address,
                        normalized_address,
                        ma_tinh, ten_tinh,
                        ma_quan_huyen, ten_quan_huyen, 
                        ma_phuong_xa, ten_phuong_xa,
                        keywords
                    FROM processed_addresses 
                    WHERE {where_clause}
                    ORDER BY full_address
                    LIMIT ?
                """
                self.logger.info(f"[QUERY] SQL: {sql}")
                self.logger.info(f"[QUERY] Params: {params + [limit]}")
                cursor.execute(sql, params + [limit])
                rows = cursor.fetchall()
                self.logger.info(f"[QUERY] Result count: {len(rows)}")
                for row in rows:
                    results.append({
                        'full_address': row['full_address'],
                        'normalized_address': row['normalized_address'],
                        'province': {'code': row['ma_tinh'], 'name': row['ten_tinh']},
                        'district': {'code': row['ma_quan_huyen'], 'name': row['ten_quan_huyen']},
                        'commune': {'code': row['ma_phuong_xa'], 'name': row['ten_phuong_xa']},
                        'keywords': row['keywords'],
                        'query_used': query,
                        'normalized_query': normalized_query
                    })
            else:
                self.logger.info("[QUERY] No keyword conditions generated. No SQL executed.")
            return results
    """Trainer cho hybrid TF-IDF + Embedding model"""
    def __init__(self, db_manager=None, embedding_model_name: str = "all-MiniLM-L6-v2", models_dir: str = "models"):
        self.db_manager = db_manager
        self.embedding_model_name = embedding_model_name
        self.models_dir = models_dir
        self.logger = logging.getLogger(__name__)
        self.tfidf_vectorizer = None
        self.tfidf_matrix = None
        self.embedding_model = None
        self.address_embeddings = None
        self.faiss_index = None
        self.address_data = []
        os.makedirs(models_dir, exist_ok=True)
        self._init_embedding_model()
    def _init_embedding_model(self):
        try:
            from sentence_transformers import SentenceTransformer
            print(f"Loading embedding model: {self.embedding_model_name}...")
            self.embedding_model = SentenceTransformer(self.embedding_model_name)
            print("Embedding model loaded successfully!")
        except ImportError:
            print("sentence-transformers not installed. Embedding features disabled.")
            print("Install with: pip install sentence-transformers")
        except Exception as e:
            print(f"Failed to load embedding model: {e}")
            print("Falling back to TF-IDF only mode...")
    def train_tfidf_model(self, documents: List[str]) -> Dict[str, any]:
        print("Training TF-IDF vectorizer...")
        self.tfidf_vectorizer = TfidfVectorizer(
            ngram_range=(1, 3),
            max_features=10000,
            min_df=1,
            max_df=0.95,
            analyzer='word',
            lowercase=True
        )
        self.tfidf_matrix = self.tfidf_vectorizer.fit_transform(documents)
        print(f"TF-IDF matrix shape: {self.tfidf_matrix.shape}")
        return {
            'vectorizer': self.tfidf_vectorizer,
            'matrix': self.tfidf_matrix,
            'shape': self.tfidf_matrix.shape,
            'features': self.tfidf_vectorizer.get_feature_names_out()[:100].tolist()
        }
    def generate_embeddings(self, texts: List[str], batch_size: int = 32) -> Optional[np.ndarray]:
        if not self.embedding_model:
            print("Embedding model not available")
            return None
        print(f"Generating embeddings for {len(texts)} texts...")
        embeddings_list = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i+batch_size]
            try:
                batch_embeddings = self.embedding_model.encode(batch, show_progress_bar=False)
                embeddings_list.extend(batch_embeddings)
            except Exception as e:
                print(f"Error in batch {i//batch_size + 1}: {e}")
                for text in batch:
                    try:
                        emb = self.embedding_model.encode([text])[0]
                        embeddings_list.append(emb)
                    except Exception as e2:
                        print(f"Failed to encode text: {text[:50]}... Error: {e2}")
                        embeddings_list.append(np.zeros(384, dtype=np.float32))
            if i % (batch_size * 10) == 0:
                print(f"Progress: {i}/{len(texts)}")
        self.address_embeddings = np.array(embeddings_list, dtype=np.float32)
        print(f"Generated embeddings shape: {self.address_embeddings.shape}")
        return self.address_embeddings
    def build_faiss_index(self) -> bool:
        if self.address_embeddings is None or self.address_embeddings.size == 0:
            print("No embeddings to index")
            return False
        try:
            print("Building FAISS index...")
            embeddings_normalized = self.address_embeddings / np.linalg.norm(
                self.address_embeddings, axis=1, keepdims=True)
            dimension = embeddings_normalized.shape[1]
            self.faiss_index = faiss.IndexFlatIP(dimension)
            self.faiss_index.add(embeddings_normalized.astype('float32'))
            print(f"Built FAISS index with {self.faiss_index.ntotal} embeddings")
            return True
        except Exception as e:
            print(f"Failed to build FAISS index: {e}")
            return False
    def train_hybrid_model(self, training_data: Dict) -> Dict[str, any]:
        print("Starting hybrid model training...")
        documents = training_data['documents']
        addresses = training_data['addresses']
        metadata = training_data['metadata']
        self.address_data = metadata
        results = {
            'tfidf': None,
            'embeddings': None,
            'faiss': False,
            'total_addresses': len(addresses)
        }
        if documents:
            results['tfidf'] = self.train_tfidf_model(documents)
        if addresses and self.embedding_model:
            embeddings = self.generate_embeddings(addresses)
            if embeddings is not None:
                results['embeddings'] = {
                    'shape': embeddings.shape,
                    'model_name': self.embedding_model_name
                }
                results['faiss'] = self.build_faiss_index()
        print("Hybrid model training completed!")
        return results
    def save_models(self, version: str = "v1.0") -> Dict[str, str]:
        saved_files = {}
        if self.tfidf_vectorizer and self.tfidf_matrix is not None:
            tfidf_path = os.path.join(self.models_dir, f"tfidf_model_{version}.pkl")
            tfidf_data = {
                'vectorizer': self.tfidf_vectorizer,
                'matrix': self.tfidf_matrix,
                'address_data': self.address_data,
                'version': version,
                'model_type': 'tfidf'
            }
            with open(tfidf_path, 'wb') as f:
                pickle.dump(tfidf_data, f)
            saved_files['tfidf'] = tfidf_path
            print(f"Saved TF-IDF model to: {tfidf_path}")
        if self.address_embeddings is not None:
            embedding_path = os.path.join(self.models_dir, f"embedding_model_{version}.pkl")
            embedding_data = {
                'embeddings': self.address_embeddings,
                'faiss_index': self.faiss_index,
                'model_name': self.embedding_model_name,
                'dimension': self.address_embeddings.shape[1] if self.address_embeddings is not None else 384,
                'address_data': self.address_data,
                'version': version,
                'model_type': 'embedding'
            }
            with open(embedding_path, 'wb') as f:
                pickle.dump(embedding_data, f)
            saved_files['embedding'] = embedding_path
            print(f"Saved embedding model to: {embedding_path}")
        if self.db_manager:
            for model_type, file_path in saved_files.items():
                self.db_manager.save_model_metadata(
                    model_type=model_type,
                    model_version=version,
                    model_path=file_path,
                    config_data={
                        'embedding_model_name': self.embedding_model_name,
                        'total_addresses': len(self.address_data)
                    }
                )
        return saved_files
    def load_models(self, version: str = None) -> Dict[str, bool]:
        loaded = {'tfidf': False, 'embedding': False}
        if version:
            tfidf_path = os.path.join(self.models_dir, f"tfidf_model_{version}.pkl")
            embedding_path = os.path.join(self.models_dir, f"embedding_model_{version}.pkl")
        else:
            if self.db_manager:
                tfidf_meta = self.db_manager.get_active_model_metadata('tfidf')
                embedding_meta = self.db_manager.get_active_model_metadata('embedding')
                tfidf_path = tfidf_meta['model_path'] if tfidf_meta else None
                embedding_path = embedding_meta['model_path'] if embedding_meta else None
            else:
                print("No version specified and no database manager available")
                return loaded
        if tfidf_path and os.path.exists(tfidf_path):
            try:
                with open(tfidf_path, 'rb') as f:
                    tfidf_data = pickle.load(f)
                self.tfidf_vectorizer = tfidf_data['vectorizer']
                self.tfidf_matrix = tfidf_data['matrix']
                self.address_data = tfidf_data['address_data']
                loaded['tfidf'] = True
                print(f"Loaded TF-IDF model from: {tfidf_path}")
            except Exception as e:
                print(f"Failed to load TF-IDF model: {e}")
        if embedding_path and os.path.exists(embedding_path):
            try:
                with open(embedding_path, 'rb') as f:
                    embedding_data = pickle.load(f)
                self.address_embeddings = embedding_data['embeddings']
                self.faiss_index = embedding_data.get('faiss_index')
                self.embedding_model_name = embedding_data.get('model_name', self.embedding_model_name)
                if self.faiss_index is None and self.address_embeddings is not None:
                    print("Rebuilding FAISS index...")
                    self.build_faiss_index()
                loaded['embedding'] = True
                print(f"Loaded embedding model from: {embedding_path}")
            except Exception as e:
                print(f"Failed to load embedding model: {e}")
        return loaded
    def get_model_info(self) -> Dict:
        info = {
            'tfidf_loaded': self.tfidf_vectorizer is not None,
            'embeddings_loaded': self.address_embeddings is not None,
            'faiss_index_built': self.faiss_index is not None
        }
        return info
