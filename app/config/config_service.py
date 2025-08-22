# Service quản lý cấu hình và lấy dữ liệu
import os

class ConfigService:
    def __init__(self, config_path: str = None):
        self.config_path = config_path or os.path.join(os.path.dirname(__file__), '../../config.json')
        self.config = None

    def load_config(self):
        """
        Load config từ file json
        """
        if os.path.exists(self.config_path):
            import json
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self.config = json.load(f)
        else:
            self.config = {}
        return self.config

    def get_data(self, file_path: str):
        """
        Lấy dữ liệu đầu vào từ file upload
        """
        with open(file_path, 'r', encoding='utf-8') as f:
            data = f.readlines()
        return data
