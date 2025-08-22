from app.db.db_config import DatabaseManager
import json

def import_jsonl_to_db(jsonl_path, db_path="vietnam_addresses.db"):
    db = DatabaseManager(db_path)
    conn = db.conn
    with open(jsonl_path, 'r', encoding='utf-8') as f:
        for line in f:
            obj = json.loads(line)
            ma_tinh = obj.get('ma_tinh')
            ten_tinh = obj.get('ten_tinh')
            ma_xa = obj.get('ma_xa')
            ten_xa = obj.get('ten_xa')
            quan_huyen = obj.get('quan_huyen')
            chuyen_doi = obj.get('chuyen_doi', [])
            don_vi_moi = ''
            tinh_thanh_moi = ''
            note = ''
            for cd in chuyen_doi:
                if 'sau_sap_nhap' in cd:
                    sau = cd['sau_sap_nhap'][0]
                    don_vi_moi = sau.get('don_vi_moi', '')
                    tinh_thanh_moi = sau.get('tinh_thanh', '')
                if 'note' in cd:
                    note = cd['note']
            raw_json = json.dumps(obj, ensure_ascii=False)
            conn.execute('''
                INSERT INTO xa_tinh_chuyendoi (ma_tinh, ten_tinh, ma_xa, ten_xa, quan_huyen, don_vi_moi, tinh_thanh_moi, note, raw_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (ma_tinh, ten_tinh, ma_xa, ten_xa, quan_huyen, don_vi_moi, tinh_thanh_moi, note, raw_json))
    conn.commit()
    print('Import xong!')

# Chạy: import_jsonl_to_db('thuvienphapluat_donvihanhchinh.jsonl')