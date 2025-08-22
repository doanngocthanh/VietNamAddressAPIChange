import sqlite3
import json
from typing import Dict, List, Optional
import logging

class DatabaseManager:
       
    def __init__(self, db_path: str = "vietnam_addresses.db"):
        self.db_path = db_path
        self.conn = None
        self.init_database()
    def init_database(self):
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        cursor = self.conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS xa_tinh_chuyendoi (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ma_tinh TEXT,
                ten_tinh TEXT,
                ma_xa TEXT,
                ten_xa TEXT,
                quan_huyen TEXT,
                don_vi_moi TEXT,
                tinh_thanh_moi TEXT,
                note TEXT,
                raw_json TEXT
            )
        ''')
        self.conn.commit()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS normalized (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                raw_address TEXT NOT NULL,
                normalized_address TEXT NOT NULL,
                keywords TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
    # Quản lý database và schema
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS normalizer_config (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                config_type TEXT NOT NULL,
                config_key TEXT NOT NULL,
                config_value TEXT NOT NULL,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(config_type, config_key)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS provinces (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ma_tinh TEXT UNIQUE NOT NULL,
                ten_tinh TEXT NOT NULL,
                ten_tinh_normalized TEXT NOT NULL,
                cap TEXT DEFAULT 'Tỉnh',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS districts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ma_quan_huyen TEXT UNIQUE NOT NULL,
                ten_quan_huyen TEXT NOT NULL,
                ten_quan_huyen_normalized TEXT NOT NULL,
                ma_tinh TEXT NOT NULL,
                cap TEXT DEFAULT 'Huyện',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (ma_tinh) REFERENCES provinces (ma_tinh)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS communes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ma_phuong_xa TEXT UNIQUE NOT NULL,
                ten_phuong_xa TEXT NOT NULL,
                ten_phuong_xa_normalized TEXT NOT NULL,
                ma_quan_huyen TEXT NOT NULL,
                ma_tinh TEXT NOT NULL,
                cap TEXT DEFAULT 'Xã',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (ma_quan_huyen) REFERENCES districts (ma_quan_huyen),
                FOREIGN KEY (ma_tinh) REFERENCES provinces (ma_tinh)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS processed_addresses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_address TEXT NOT NULL,
                normalized_address TEXT NOT NULL,
                ma_tinh TEXT,
                ten_tinh TEXT,
                ma_quan_huyen TEXT,
                ten_quan_huyen TEXT,
                ma_phuong_xa TEXT,
                ten_phuong_xa TEXT,
                keywords TEXT,
                vector_index INTEGER,
                embedding_vector TEXT,
                has_embedding INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS addresses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_address TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS model_metadata (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                model_type TEXT NOT NULL,
                model_version TEXT NOT NULL,
                model_path TEXT NOT NULL,
                config_data TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_active INTEGER DEFAULT 1
            )
        ''')
        self.conn.commit()
    def get_normalizer_config(self, config_type: str) -> Optional[Dict[str, str]]:
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT config_key, config_value, description
            FROM normalizer_config
            WHERE config_type = ?
        ''', (config_type,))
        rows = cursor.fetchall()
        result = []
        for row in rows:
            result.append({
                "config_key": row["config_key"],
                "config_value": row["config_value"],
                "description": row["description"] or ""
            })
        return result

    def get_config(self, config_key: str, config_type: str = None):
        """Lấy giá trị cấu hình từ bảng normalizer_config theo key (và loại nếu có)"""
        cursor = self.conn.cursor()
        if config_type:
            cursor.execute("SELECT config_value FROM normalizer_config WHERE config_key = ? AND config_type = ?", (config_key, config_type))
        else:
            cursor.execute("SELECT config_value FROM normalizer_config WHERE config_key = ?", (config_key,))
        row = cursor.fetchone()
        return row[0] if row else None
    def update_normalizer_config(self, config_type: str, config_key: str, config_value: str, description: Optional[str] = None):
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO normalizer_config (config_type, config_key, config_value, description, created_at)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(config_type, config_key) DO UPDATE SET
                config_value = excluded.config_value,
                description = excluded.description,
                created_at = CURRENT_TIMESTAMP
        ''', (config_type, config_key, config_value, description))
        self.conn.commit()
    def save_model_metadata(self, model_type: str, model_version: str, model_path: str, config_data: Optional[Dict] = None):
        cursor = self.conn.cursor()
        config_data_json = json.dumps(config_data) if config_data else None
        cursor.execute('''
            INSERT INTO model_metadata (model_type, model_version, model_path, config_data, created_at)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
        ''', (model_type, model_version, model_path, config_data_json))
        self.conn.commit()
    def get_active_model_metadata(self, model_type: str = None) -> Optional[Dict[str, str]]:
        cursor = self.conn.cursor()
        if model_type:
            cursor.execute('''
                SELECT model_type, model_version, model_path, config_data
                FROM model_metadata
                WHERE is_active = 1 AND model_type = ?
                ORDER BY id DESC LIMIT 1
            ''', (model_type,))
        else:
            cursor.execute('''
                SELECT model_type, model_version, model_path, config_data
                FROM model_metadata
                WHERE is_active = 1
                ORDER BY id DESC LIMIT 1
            ''')
        row = cursor.fetchone()
        if row:
            return {
                "model_type": row["model_type"],
                "model_version": row["model_version"],
                "model_path": row["model_path"],
                "config_data": json.loads(row["config_data"]) if row["config_data"] else {}
            }
        return None
    def close(self):
        if self.conn:
            self.conn.close()
