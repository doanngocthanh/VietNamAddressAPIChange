#/workspaces/VietNamAddressAPIChange/app/data/data_processor.py
import json
from typing import Dict, List, Optional
from app.db.db_config import DatabaseManager
from app.data.OptimizedAddressNormalizer import OptimizedAddressNormalizer
import logging


class AddressDataProcessor:
    def get_training_data(self) -> dict:
        """
        Lấy dữ liệu để train model từ bảng processed_addresses
        """
        cursor = self.db_manager.conn.cursor()
        cursor.execute('''
            SELECT id, full_address, normalized_address,
                   ma_tinh, ten_tinh, ma_quan_huyen, ten_quan_huyen,
                   ma_phuong_xa, ten_phuong_xa, keywords
            FROM processed_addresses
            ORDER BY id
        ''')
        rows = cursor.fetchall()
        training_data = {
            'documents': [],
            'addresses': [],
            'metadata': []
        }
        normalizer = OptimizedAddressNormalizer(self.db_manager)
        for row in rows:
            # Document cho TF-IDF: dùng full_address (có dấu)
            full_address = row[1]
            normalized_address = row[2]
            keywords = normalizer.extract_keywords(full_address)
            training_data['documents'].append(full_address)
            training_data['addresses'].append(full_address)
            metadata = {
                'id': row[0],
                'full_address': full_address,
                'normalized_address': normalized_address,
                'codes': {
                    'province': {'code': row[3], 'name': row[4]},
                    'district': {'code': row[5], 'name': row[6]},
                    'commune': {'code': row[7], 'name': row[8]}
                },
                'keywords': keywords
            }
            training_data['metadata'].append(metadata)
        return training_data
    def get_statistics(self):
        """
        Trả về thống kê số lượng địa chỉ đã xử lý
        """
        cursor = self.db_manager.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM processed_addresses")
        count = cursor.fetchone()[0]
        return {"processed_count": count}
    """Xử lý và chuẩn hóa dữ liệu địa chỉ từ database thành training data"""

    def __init__(self, db_manager: DatabaseManager = None):
        self.db_manager = db_manager or DatabaseManager()
        self.normalizer = OptimizedAddressNormalizer(self.db_manager)
        self.logger = logging.getLogger(__name__)

    def process_all_addresses(self):
        """
        Xử lý tất cả địa chỉ từ raw data thành processed data (chuẩn AddressDataProcessor)
        """
        cursor = self.db_manager.conn.cursor()
        # Xóa dữ liệu cũ
        cursor.execute('DELETE FROM processed_addresses')
        # Lấy tất cả địa chỉ đầy đủ 3 cấp
        cursor.execute('''
            SELECT
                c.ma_phuong_xa, c.ten_phuong_xa, c.cap as cap_xa,
                d.ma_quan_huyen, d.ten_quan_huyen, d.cap as cap_huyen,
                p.ma_tinh, p.ten_tinh, p.cap as cap_tinh
            FROM communes c
            JOIN districts d ON c.ma_quan_huyen = d.ma_quan_huyen
            JOIN provinces p ON c.ma_tinh = p.ma_tinh
        ''')
        results = cursor.fetchall()
        processed_count = 0
        self.logger.info(f"Processing {len(results)} addresses...")
        for i, row in enumerate(results):
            # Tạo địa chỉ đầy đủ
            full_address = f"{row[1]}, {row[4]}, {row[7]}"
            normalized_address = self.normalizer.normalize_text(full_address) if hasattr(self.normalizer, 'normalize_text') else full_address
            # Chuẩn bị data cho variations
            commune_data = {
                'ten_phuong_xa': row[1],
                'cap_xa': row[2],
                'ten_quan_huyen': row[4], 
                'cap_huyen': row[5],
                'ten_tinh': row[7],
                'cap_tinh': row[8]
            }
            # Tạo variations (list of strings)
            variations = []
            if hasattr(self.normalizer, 'generate_address_variations'):
                try:
                    variations = self.normalizer.generate_address_variations(commune_data)
                except Exception as e:
                    self.logger.error(f"Error generating address variations for '{commune_data}': {e}")
            # Sinh từ khóa tự động giống UI
            auto_keywords = []
            if hasattr(self.normalizer, 'extract_keywords'):
                try:
                    auto_keywords = self.normalizer.extract_keywords(full_address)
                except Exception as e:
                    self.logger.error(f"Error extracting keywords from '{full_address}': {e}")
            # Lưu vào database (keywords là auto_keywords, variations có thể dùng cho training hoặc debug)
            keywords = ' '.join(auto_keywords)
            cursor.execute('''
                INSERT INTO processed_addresses
                (full_address, normalized_address, ma_tinh, ten_tinh,
                 ma_quan_huyen, ten_quan_huyen, ma_phuong_xa, ten_phuong_xa,
                 keywords, vector_index)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                full_address, normalized_address,
                row[6], row[7], row[3], row[4], row[0], row[1],
                keywords, i
            ))
            processed_count += 1
            if processed_count % 1000 == 0:
                self.logger.info(f"Progress: {processed_count}/{len(results)} addresses...")
                self.db_manager.conn.commit()
        self.db_manager.conn.commit()
        self.logger.info(f"Completed processing {processed_count} addresses")
        return processed_count
