import logging
import re

class DataService:
    """
    Service xử lý dữ liệu địa chỉ từ database, chuẩn hóa, tạo dữ liệu train
    """
    def __init__(self, db_service):
        self.db_service = db_service
        self.logger = logging.getLogger(__name__)

    def normalize(self, text):
        """
        Chuẩn hóa địa chỉ: viết thường, loại bỏ dấu, chuẩn hóa khoảng trắng
        """
        try:
            text = text.lower()
            text = re.sub(r'[áàảãạăắằẳẵặâấầẩẫậ]', 'a', text)
            text = re.sub(r'[éèẻẽẹêếềểễệ]', 'e', text)
            text = re.sub(r'[óòỏõọôốồổỗộơớờởỡợ]', 'o', text)
            text = re.sub(r'[íìỉĩị]', 'i', text)
            text = re.sub(r'[úùủũụưứừửữự]', 'u', text)
            text = re.sub(r'[ýỳỷỹỵ]', 'y', text)
            text = re.sub(r'[đ]', 'd', text)
            text = re.sub(r'\s+', ' ', text)
            return text.strip()
        except Exception as e:
            self.logger.error(f"Failed to normalize text: {e}")
            return text

    def prepare_training_data(self):
        """
        Tạo dict dữ liệu train từ DB
        """
        try:
            rows = self.db_service.fetch_all()
            documents = [row[0] for row in rows]
            addresses = [self.normalize(row[0]) for row in rows]
            metadata = [{'raw': r[0], 'normalized': self.normalize(r[0])} for r in rows]
            self.logger.info(f"Prepared training data: {len(documents)} records")
            return {
                'documents': documents,
                'addresses': addresses,
                'metadata': metadata
            }
        except Exception as e:
            self.logger.error(f"Failed to prepare training data: {e}")
            return {'documents': [], 'addresses': [], 'metadata': []}
