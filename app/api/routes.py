# API chuyển đổi địa chỉ sang địa chỉ mới (dựa trên bảng chuyển đổi)

import os
import json
# API import dữ liệu chuyển đổi từ file jsonl

from app.data.KeywordConsistencyChecker import KeywordConsistencyChecker
from app.data.PipelineOptimizer import PipelineOptimizer
# API: Kiểm tra đồng bộ từ khóa giữa train và query



from app.data.address_normalizer import ImprovedAddressNormalizer

from fastapi import Request

from fastapi import APIRouter, Request, Form
from fastapi import Body
from fastapi.responses import JSONResponse

import logging
from app.api_client.api_client import DataSyncManager
from app.db.db_config import DatabaseManager
async def get_chuyendoi(ma_xa: str = '', ma_tinh: str = ''):
    conn = db_manager.conn
    create_chuyendoi_table(conn)
    query = 'SELECT * FROM xa_tinh_chuyendoi WHERE 1=1'
    params = []
    if ma_xa:
        query += ' AND ma_xa=?'
        params.append(ma_xa)
    if ma_tinh:
        query += ' AND ma_tinh=?'
        params.append(ma_tinh)
    cursor = conn.execute(query, params)
    rows = cursor.fetchall()
    return [dict(row) for row in rows]
from app.data.data_processor import AddressDataProcessor
from app.trainer.trainer_service import TrainerService

router = APIRouter()

logger = logging.getLogger(__name__)
db_manager = DatabaseManager()
sync_manager = DataSyncManager(db_manager)
address_processor = AddressDataProcessor(db_manager)
trainer_service = TrainerService(db_manager=db_manager)
 
@router.post('/fetch-data')
async def fetch_data():
    """
    Gọi SOAP API lấy dữ liệu hành chính, lưu vào DB (dùng DataSyncManager)
    """
    try:
        stats = sync_manager.sync_all_data()
        logger.info(f"Fetched and saved {stats['provinces']} provinces, {stats['districts']} districts, {stats['communes']} communes")
        return JSONResponse({'message': 'Đã lấy và lưu dữ liệu vào DB', 'stats': stats})
    except Exception as e:
        logger.error(f"Failed to fetch/save data: {e}")
        return JSONResponse({'error': str(e)}, status_code=500)

@router.post('/train')
async def train():
    """
    Tạo dữ liệu train từ DB, chuẩn hóa, huấn luyện model, lưu model
    """
    try:
        # Lấy dữ liệu train chuẩn từ processed_addresses
        training_data = address_processor.get_training_data() if hasattr(address_processor, 'get_training_data') else None
        train_count = len(training_data['documents']) if training_data and 'documents' in training_data else 0
        # Train model bằng HybridModelTrainer
        result = trainer_service.train(training_data)
        trainer_service.save_model()
        logger.info(f"Training completed with {train_count} samples")
        # Chỉ trả về thông tin đơn giản, không trả về object không serializable
        safe_result = {}
        if result:
            if 'tfidf' in result and result['tfidf']:
                safe_result['tfidf'] = {
                    'shape': result['tfidf'].get('shape'),
                    'features': result['tfidf'].get('features')
                }
            if 'embeddings' in result and result['embeddings']:
                safe_result['embeddings'] = {
                    'shape': result['embeddings'].get('shape'),
                    'model_name': result['embeddings'].get('model_name')
                }
            if 'faiss' in result:
                safe_result['faiss'] = result['faiss']
            if 'total_addresses' in result:
                safe_result['total_addresses'] = result['total_addresses']
        return JSONResponse({'message': 'Train thành công', 'train_count': train_count, 'result': safe_result})
    except Exception as e:
        logger.error(f"Failed to train: {e}")
        return JSONResponse({'error': str(e)}, status_code=500)

@router.post('/query')
async def query(address: str = Form(...)):
    """
    Truy vấn model đã train
    """
    try:
        # Load model nếu chưa có
        info = trainer_service.get_model_info() if hasattr(trainer_service, 'get_model_info') else None
        if not info or not info.get('tfidf_loaded'):
            trainer_service.load_model()
            info = trainer_service.get_model_info() if hasattr(trainer_service, 'get_model_info') else None

        # Thực hiện truy vấn thực tế
        # Nếu muốn truy vấn SQL trực tiếp, dùng hàm query_address_sql
        if hasattr(trainer_service.trainer, 'query_address_sql'):
            results = trainer_service.trainer.query_address_sql(address, limit=5)
            return JSONResponse({'model_info': info, 'query': address, 'results': results})
        # Nếu không, fallback sang truy vấn model
        result = None
        if hasattr(trainer_service.trainer, 'query_address'):
            result = trainer_service.trainer.query_address(address)
            if result and 'results' in result:
                return JSONResponse({'model_info': info, 'query': address, 'results': result['results']})
            else:
                return JSONResponse({'model_info': info, 'query': address, 'result': result})
        else:
            return JSONResponse({'model_info': info, 'query': address, 'result': {'info': info}})
    except Exception as e:
        logger.error(f"Failed to query: {e}")
        return JSONResponse({'error': str(e)}, status_code=500)

@router.post('/sync-data')
async def sync_data():
    """
    Gọi SOAP API, lấy dữ liệu hành chính, lưu vào DB
    """
    stats = sync_manager.sync_all_data()
    return JSONResponse({
        'message': 'Đã đồng bộ dữ liệu từ SOAP API vào DB',
        'stats': stats
    })

@router.post('/process-addresses')
async def process_addresses():
    """
    Xử lý và chuẩn hóa dữ liệu địa chỉ, sinh training data
    """
    count = address_processor.process_all_addresses()
    stats = address_processor.get_statistics()
    return JSONResponse({
        'message': f'Đã xử lý {count} địa chỉ',
        'stats': stats
    })
@router.get('/train-result')
async def train_result(request: Request):
    """
    Render kết quả training ra HTML
    """
    # Giả sử kết quả training lưu trong trainer_service hoặc lấy từ DB
    info = None
    train_count = 0
    result = None
    message = "Không có dữ liệu training."
    try:
        # Nếu có hàm lấy kết quả training, sử dụng
        if hasattr(request.app.state, 'train_result'):
            train_data = request.app.state.train_result
            message = train_data.get('message', '')
            train_count = train_data.get('train_count', 0)
            result = train_data.get('result', None)
        else:
            # Hoặc lấy từ trainer_service nếu có
            if 'trainer_service' in globals():
                info = trainer_service.get_model_info()
                message = "Train thành công" if info else message
                result = info
    except Exception as e:
        message = f"Lỗi: {e}"
    return templates.TemplateResponse("train_result.html", {
        "request": request,
        "message": message,
        "train_count": train_count,
        "result": result
    })@router.get('/normalized')
async def get_normalized():
    cursor = db_manager.conn.cursor()
    cursor.execute('SELECT id, raw_address, normalized_address, keywords FROM normalized ORDER BY id DESC')
    rows = cursor.fetchall()
    return [dict(row) for row in rows]

@router.post('/normalized')
async def add_normalized(data: dict):
    raw = data.get('raw_address', '')
    normalizer = ImprovedAddressNormalizer()
    normalized = normalizer.normalize_text(raw)
    keywords = ','.join(normalizer.extract_comprehensive_keywords(raw))
    cursor = db_manager.conn.cursor()
    cursor.execute('INSERT INTO normalized (raw_address, normalized_address, keywords) VALUES (?, ?, ?)', (raw, normalized, keywords))
    db_manager.conn.commit()
    return {'message': 'Thêm thành công'}

@router.put('/normalized/{id}')
async def update_normalized(id: int, data: dict):
    raw = data.get('raw_address', '')
    normalizer = ImprovedAddressNormalizer()
    normalized = normalizer.normalize_text(raw)
    keywords = ','.join(normalizer.extract_comprehensive_keywords(raw))
    cursor = db_manager.conn.cursor()
    cursor.execute('UPDATE normalized SET raw_address=?, normalized_address=?, keywords=? WHERE id=?', (raw, normalized, keywords, id))
    db_manager.conn.commit()
    return {'message': 'Cập nhật thành công'}

@router.delete('/normalized/{id}')
async def delete_normalized(id: int):
    cursor = db_manager.conn.cursor()
    cursor.execute('DELETE FROM normalized WHERE id=?', (id,))
    db_manager.conn.commit()
    return {'message': 'Xóa thành công'}
@router.post('/debug-keywords')
async def debug_keywords(address: str = Form(...)):
    """
    API để show các từ khóa tự sinh từ dữ liệu đầu vào (debug extract_keywords/comprehensive_keywords)
    """
    normalizer = ImprovedAddressNormalizer()
    keywords_basic = normalizer.extract_keywords(address)
    keywords_comprehensive = []
    if hasattr(normalizer, 'extract_comprehensive_keywords'):
        try:
            keywords_comprehensive = normalizer.extract_comprehensive_keywords(address)
        except Exception as e:
            keywords_comprehensive = [f"Error: {e}"]
    return {
        'input': address,
        'keywords_basic': keywords_basic,
        'keywords_comprehensive': keywords_comprehensive
    }
@router.post('/generate-variations')
async def generate_variations(
    ten_phuong_xa: str = Form(''),
    ten_quan_huyen: str = Form(''),
    ten_tinh: str = Form('')
):
    """
    API sinh các địa chỉ hoàn chỉnh từ 1, 2, 3 cấp hành chính
    """
    # Chuẩn bị dữ liệu đầu vào cho normalizer
    commune_data = {
        'ten_phuong_xa': ten_phuong_xa,
        'cap_xa': 'Xã' if ten_phuong_xa else '',
        'ten_quan_huyen': ten_quan_huyen,
        'cap_huyen': 'Huyện' if ten_quan_huyen else '',
        'ten_tinh': ten_tinh,
        'cap_tinh': 'Tỉnh' if ten_tinh else ''
    }
    normalizer = ImprovedAddressNormalizer()
    variations = []
    if hasattr(normalizer, 'generate_address_variations'):
        try:
            variations = normalizer.generate_address_variations(commune_data)
        except Exception as e:
            variations = [f"Error: {e}"]
    return {
        'input': commune_data,
        'variations': variations
    }
@router.get('/auto-generated-data')
async def auto_generated_data():
    """
    API trả về toàn bộ dữ liệu đã xử lý (processed_addresses) kèm từ khóa và các biến thể tự sinh từ DB
    """
    from app.db.db_config import DatabaseManager
    from app.data.address_normalizer import ImprovedAddressNormalizer
    db_manager = DatabaseManager()
    normalizer = ImprovedAddressNormalizer(db_manager)
    cursor = db_manager.conn.cursor()
    cursor.execute('SELECT id, full_address, normalized_address, keywords FROM processed_addresses ORDER BY id LIMIT 200')
    rows = cursor.fetchall()
    data = []
    for row in rows:
        variations = normalizer.generate_address_variations(row['full_address']) if hasattr(normalizer, 'generate_address_variations') else []
        keywords = normalizer.extract_keywords(row['full_address']) if hasattr(normalizer, 'extract_keywords') else []
        data.append({
            'id': row['id'],
            'full_address': row['full_address'],
            'normalized_address': row['normalized_address'],
            'db_keywords': row['keywords'],
            'auto_keywords': keywords,
            'auto_variations': variations
        })
    return {'data': data}
@router.get('/debug/keyword-consistency')
async def debug_keyword_consistency():
    db_manager = DatabaseManager()
    normalizer = ImprovedAddressNormalizer(db_manager)
    checker = KeywordConsistencyChecker(db_manager, normalizer)
    # Lấy 50 địa chỉ mẫu từ DB
    cursor = db_manager.conn.cursor()
    cursor.execute('SELECT full_address FROM processed_addresses ORDER BY RANDOM() LIMIT 50')
    rows = cursor.fetchall()
    sample_addresses = [row[0] for row in rows]
    result = checker.compare_train_vs_query_keywords(sample_addresses)
    return {'result': result}

# API: Tối ưu pipeline xử lý địa chỉ
@router.get('/debug/pipeline-optimize')
async def debug_pipeline_optimize():
    optimizer = PipelineOptimizer()
    result = optimizer.optimize_pipeline()
    return {'result': result}
from fastapi import UploadFile, File

# API import dữ liệu chuyển đổi từ file jsonl (upload file)
@router.post('/chuyendoi/import')
async def import_chuyendoi(file: UploadFile = File(...)):
    conn = db_manager.conn
    if not file.filename.endswith('.jsonl'):
        return {'error': 'Chỉ nhận file .jsonl'}
    # Xóa toàn bộ dữ liệu chuyển đổi cũ trước khi import mới
    conn.execute('DELETE FROM xa_tinh_chuyendoi')
    conn.commit()
    content = await file.read()
    lines = content.decode('utf-8').splitlines()
    count = 0
    for line in lines:
        if not line.strip():
            continue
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
                sau_list = cd['sau_sap_nhap']
                if isinstance(sau_list, list) and len(sau_list) > 0:
                    sau = sau_list[0]
                    don_vi_moi = sau.get('don_vi_moi', '')
                    tinh_thanh_moi = sau.get('tinh_thanh', '')
            if 'note' in cd:
                note = cd['note']
        # Nếu không có don_vi_moi, tự động lấy quan_huyen + ten_tinh làm địa chỉ mới
        if not don_vi_moi:
            if quan_huyen and ten_tinh:
                don_vi_moi = f"{quan_huyen}, {ten_tinh}"
        raw_json = json.dumps(obj, ensure_ascii=False)
        conn.execute('''
            INSERT INTO xa_tinh_chuyendoi (ma_tinh, ten_tinh, ma_xa, ten_xa, quan_huyen, don_vi_moi, tinh_thanh_moi, note, raw_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (ma_tinh, ten_tinh, ma_xa, ten_xa, quan_huyen, don_vi_moi, tinh_thanh_moi, note, raw_json))
        count += 1
    conn.commit()
    return {'message': f'Import thành công {count} dòng'}
# API thêm bản ghi chuyển đổi
@router.post('/chuyendoi/add')
async def add_chuyendoi(data: dict):
    conn = db_manager.conn
    ma_tinh = data.get('ma_tinh')
    ten_tinh = data.get('ten_tinh')
    ma_xa = data.get('ma_xa')
    ten_xa = data.get('ten_xa')
    quan_huyen = data.get('quan_huyen')
    don_vi_moi = data.get('don_vi_moi', '')
    tinh_thanh_moi = data.get('tinh_thanh_moi', '')
    note = data.get('note', '')
    raw_json = json.dumps(data, ensure_ascii=False)
    conn.execute('''
        INSERT INTO xa_tinh_chuyendoi (ma_tinh, ten_tinh, ma_xa, ten_xa, quan_huyen, don_vi_moi, tinh_thanh_moi, note, raw_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (ma_tinh, ten_tinh, ma_xa, ten_xa, quan_huyen, don_vi_moi, tinh_thanh_moi, note, raw_json))
    db_manager.conn.commit()
    return {'message': 'Thêm thành công'}
# API sửa bản ghi chuyển đổi
@router.put('/chuyendoi/update/{id}')
async def update_chuyendoi(id: int, data: dict):
    conn = db_manager.conn
    ma_tinh = data.get('ma_tinh')
    ten_tinh = data.get('ten_tinh')
    ma_xa = data.get('ma_xa')
    ten_xa = data.get('ten_xa')
    quan_huyen = data.get('quan_huyen')
    don_vi_moi = data.get('don_vi_moi', '')
    tinh_thanh_moi = data.get('tinh_thanh_moi', '')
    note = data.get('note', '')
    raw_json = json.dumps(data, ensure_ascii=False)
    conn.execute('''
        UPDATE xa_tinh_chuyendoi SET ma_tinh=?, ten_tinh=?, ma_xa=?, ten_xa=?, quan_huyen=?, don_vi_moi=?, tinh_thanh_moi=?, note=?, raw_json=? WHERE id=?
    ''', (ma_tinh, ten_tinh, ma_xa, ten_xa, quan_huyen, don_vi_moi, tinh_thanh_moi, note, raw_json, id))
    db_manager.conn.commit()
    return {'message': 'Cập nhật thành công'}
# API xóa bản ghi chuyển đổi
@router.delete('/chuyendoi/delete/{id}')
async def delete_chuyendoi(id: int):
    conn = db_manager.conn
    conn.execute('DELETE FROM xa_tinh_chuyendoi WHERE id=?', (id,))
    db_manager.conn.commit()
    return {'message': 'Xóa thành công'}
@router.post('/chuyendoi')
async def api_chuyendoi(ma_xa: str = Form(...), ma_tinh: str = Form(...)):
    conn = db_manager.conn
    query = '''SELECT * FROM xa_tinh_chuyendoi WHERE ma_xa = ? AND ma_tinh = ? LIMIT 1'''
    cursor = conn.execute(query, (ma_xa, ma_tinh))
    row = cursor.fetchone()
    if row:
        # Lấy thông tin sau sáp nhập từ trường raw_json
        raw_json = row['raw_json']
        try:
            obj = json.loads(raw_json)
            chuyen_doi = obj.get('chuyen_doi', [])
            new_addr = ''
            for cd in chuyen_doi:
                if 'sau_sap_nhap' in cd:
                    sau_list = cd['sau_sap_nhap']
                    if isinstance(sau_list, list) and len(sau_list) > 0:
                        sau = sau_list[0]
                        don_vi_moi = sau.get('don_vi_moi', '')
                        tinh_thanh_moi = sau.get('tinh_thanh', '')
                        if don_vi_moi and tinh_thanh_moi:
                            new_addr = f"{don_vi_moi}, {tinh_thanh_moi}"
                        elif don_vi_moi:
                            new_addr = don_vi_moi
                        elif tinh_thanh_moi:
                            new_addr = tinh_thanh_moi
                        break
            if not new_addr:
                quan_huyen = row['quan_huyen']
                ten_tinh = row['ten_tinh']
                if quan_huyen and ten_tinh:
                    new_addr = f"{quan_huyen}, {ten_tinh}"
                elif ten_tinh:
                    new_addr = ten_tinh
        # Nếu không có sau_sap_nhap thì chỉ lấy huyện, tỉnh (bỏ xã)
       
        except Exception as e:
            new_addr = row['don_vi_moi'] or row['tinh_thanh_moi']
        if new_addr:
            return {'new_address': new_addr, 'info': dict(row)}
    return {'error': 'Không tìm thấy chuyển đổi phù hợp'}