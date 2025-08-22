# Service train model
import os
import logging
from app.trainer.hybrid_model_trainer import HybridModelTrainer

class TrainerService:
    """
    Service huấn luyện, lưu, tải model hybrid, tích hợp db_manager
    """
    def __init__(self, models_dir='models', db_manager=None):
        self.logger = logging.getLogger(__name__)
        self.trainer = HybridModelTrainer(models_dir=models_dir, db_manager=db_manager)

    def train(self, training_data):
        try:
            result = self.trainer.train_hybrid_model(training_data)
            self.logger.info(f"Training completed: {result}")
            return result
        except Exception as e:
            self.logger.error(f"Failed to train model: {e}")
            return {}

    def save_model(self, version='v1.0'):
        try:
            saved = self.trainer.save_models(version)
            self.logger.info(f"Model saved: {saved}")
            return saved
        except Exception as e:
            self.logger.error(f"Failed to save model: {e}")
            return {}

    def load_model(self, version=None):
        try:
            loaded = self.trainer.load_models(version) if hasattr(self.trainer, 'load_models') else None
            # Cập nhật trạng thái đã load
            self.trainer.tfidf_loaded = self.trainer.tfidf_vectorizer is not None
            self.trainer.embeddings_loaded = self.trainer.address_embeddings is not None
            self.trainer.faiss_index_built = self.trainer.faiss_index is not None
            self.logger.info(f"Model loaded: {loaded}")
            return loaded
        except Exception as e:
            self.logger.error(f"Failed to load model: {e}")
            return {}

    def get_model_info(self):
        return {
            'tfidf_loaded': getattr(self.trainer, 'tfidf_loaded', False),
            'embeddings_loaded': getattr(self.trainer, 'embeddings_loaded', False),
            'faiss_index_built': getattr(self.trainer, 'faiss_index_built', False)
        }

    def get_model_info(self):
        try:
            info = self.trainer.get_model_info()
            self.logger.info(f"Model info: {info}")
            return info
        except Exception as e:
            self.logger.error(f"Failed to get model info: {e}")
            return {}
