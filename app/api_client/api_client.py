import requests
import xml.etree.ElementTree as ET
from typing import List, Dict, Optional
import logging
from app.db.db_config import DatabaseManager

class VietnamAdministrativeAPIClient:
    """Client để gọi API lấy dữ liệu địa danh Việt Nam"""
    def __init__(self, base_url: str = "https://danhmuchanhchinh.gso.gov.vn/DMDVHC.asmx"):
        self.base_url = base_url
        self.headers = {"Content-Type": "text/xml; charset=utf-8"}
        self.session = requests.Session()
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)

    def _call_api(self, action: str, body: str) -> Optional[ET.Element]:
        headers = self.headers.copy()
        headers["SOAPAction"] = f"http://tempuri.org/{action}"
        envelope = f"""
        <soap:Envelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
                       xmlns:xsd="http://www.w3.org/2001/XMLSchema"
                       xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
          <soap:Body>
            {body}
          </soap:Body>
        </soap:Envelope>
        """.strip()
        try:
            resp = self.session.post(
                self.base_url,
                data=envelope.encode("utf-8"),
                headers=headers,
                timeout=30
            )
            resp.raise_for_status()
            self.logger.info(f"SOAP Response (action={action}):\n{resp.text}")
            if resp.text.strip().lower().startswith("<html"):
                self.logger.error(f"SOAP API trả về HTML, không phải XML. Nội dung:\n{resp.text}")
                return None
            # Parse outer XML
            root = ET.fromstring(resp.text)
            ns = {'soap': 'http://schemas.xmlsoap.org/soap/envelope/', 'ns': 'http://tempuri.org/'}
            # Tìm phần kết quả bên trong theo action
            result_tag = None
            if action == "DanhMucTinh":
                result_tag = 'ns:DanhMucTinhResult'
            elif action == "DanhMucQuanHuyen":
                result_tag = 'ns:DanhMucQuanHuyenResult'
            elif action == "DanhMucPhuongXa":
                result_tag = 'ns:DanhMucPhuongXaResult'
            if result_tag:
                result_elem = root.find(f'.//{result_tag}', ns)
                if result_elem is not None:
                    # Nếu .text rỗng, serialize lại toàn bộ node con
                    inner_xml = ET.tostring(result_elem, encoding="utf-8")
                    return ET.fromstring(inner_xml)
                else:
                    self.logger.error(f"Không tìm thấy phần {result_tag} hoặc nội dung rỗng.")
                    return None
            else:
                self.logger.error(f"Không xác định được result_tag cho action {action}")
                return None
        except Exception as e:
            self.logger.error(f"API call failed for action {action}: {e}")
            return None

    def get_provinces(self, date: str = "2025-08-01") -> List[Dict[str, str]]:
        body = f"""<DanhMucTinh xmlns=\"http://tempuri.org/\"><DenNgay>{date}</DenNgay></DanhMucTinh>"""
        root = self._call_api("DanhMucTinh", body)
        return self._parse_result(root)

    def get_districts(self, ma_tinh: str, date: str = "2025-08-01") -> List[Dict[str, str]]:
        body = f"""<DanhMucQuanHuyen xmlns=\"http://tempuri.org/\"><DenNgay>{date}</DenNgay><Tinh>{ma_tinh}</Tinh></DanhMucQuanHuyen>"""
        root = self._call_api("DanhMucQuanHuyen", body)
        return self._parse_result(root)

    def get_communes(self, ma_tinh: str, ma_huyen: str, date: str = "2025-08-01") -> List[Dict[str, str]]:
        body = f"""<DanhMucPhuongXa xmlns=\"http://tempuri.org/\"><DenNgay>{date}</DenNgay><Tinh>{ma_tinh}</Tinh><QuanHuyen>{ma_huyen}</QuanHuyen></DanhMucPhuongXa>"""
        root = self._call_api("DanhMucPhuongXa", body)
        return self._parse_result(root)

    def _parse_result(self, root: Optional[ET.Element]) -> List[Dict[str, str]]:
        if root is None:
            return []
        def find_no_ns(elem, name):
            for child in elem.iter():
                if child.tag.split('}')[-1] == name:
                    return child
            return None
        doc_elem = find_no_ns(root, "DocumentElement")
        if doc_elem is None:
            return []
        items = []
        for table in doc_elem:
            if table.tag.split('}')[-1] == "TABLE":
                record = {child.tag.split('}')[-1]: (child.text or "") for child in table}
                items.append(record)
        return items

class DataSyncManager:
    """Quản lý việc đồng bộ dữ liệu từ API vào database"""
    def __init__(self, db_manager: DatabaseManager = None):
        self.db_manager = db_manager or DatabaseManager()
        self.api_client = VietnamAdministrativeAPIClient()
        self.logger = logging.getLogger(__name__)

    def sync_all_data(self, date: str = "2025-08-01") -> Dict[str, int]:
        stats = {"provinces": 0, "districts": 0, "communes": 0, "errors": 0}
        try:
            self.logger.info("Starting full data sync...")
            provinces = self.api_client.get_provinces(date)
            if provinces:
                self._save_provinces(provinces)
                stats["provinces"] = len(provinces)
                self.logger.info(f"Synced {len(provinces)} provinces")
                for i, province in enumerate(provinces):
                    ma_tinh = province.get('MaTinh', '')
                    ten_tinh = province.get('TenTinh', '')
                    if not ma_tinh:
                        continue
                    try:
                        districts = self.api_client.get_districts(ma_tinh, date)
                        if districts:
                            self._save_districts(districts, ma_tinh)
                            stats["districts"] += len(districts)
                            for district in districts:
                                ma_quan_huyen = district.get('MaQuanHuyen', district.get('MaHuyen', ''))
                                if not ma_quan_huyen:
                                    continue
                                try:
                                    communes = self.api_client.get_communes(ma_tinh, ma_quan_huyen, date)
                                    if communes:
                                        self._save_communes(communes, ma_tinh, ma_quan_huyen)
                                        stats["communes"] += len(communes)
                                except Exception as e:
                                    self.logger.error(f"Error syncing communes for {ma_quan_huyen}: {e}")
                                    stats["errors"] += 1
                    except Exception as e:
                        self.logger.error(f"Error syncing districts for {ten_tinh}: {e}")
                        stats["errors"] += 1
                    if (i + 1) % 5 == 0:
                        self.logger.info(f"Progress: {i+1}/{len(provinces)} provinces processed")
            self.logger.info(f"Sync completed. Stats: {stats}")
            return stats
        except Exception as e:
            self.logger.error(f"Sync failed: {e}")
            stats["errors"] += 1
            return stats

    def _save_provinces(self, provinces: List[Dict[str, str]]):
        from app.data.address_normalizer import ImprovedAddressNormalizer
        normalizer = ImprovedAddressNormalizer(self.db_manager)
        cursor = self.db_manager.conn.cursor()
        for province in provinces:
            ma_tinh = province.get('MaTinh', '')
            ten_tinh = province.get('TenTinh', '')
            cap = province.get('Cap', 'Tỉnh')
            if ma_tinh and ten_tinh:
                cursor.execute('''
                    INSERT OR REPLACE INTO provinces
                    (ma_tinh, ten_tinh, ten_tinh_normalized, cap)
                    VALUES (?, ?, ?, ?)
                ''', (ma_tinh, ten_tinh, normalizer.normalize_text(ten_tinh), cap))
        self.db_manager.conn.commit()

    def _save_districts(self, districts: List[Dict[str, str]], ma_tinh: str):
        from app.data.address_normalizer import ImprovedAddressNormalizer
        normalizer = ImprovedAddressNormalizer(self.db_manager)
        cursor = self.db_manager.conn.cursor()
        for district in districts:
            ma_quan_huyen = district.get('MaQuanHuyen', district.get('MaHuyen', ''))
            ten_quan_huyen = district.get('TenQuanHuyen', district.get('TenHuyen', ''))
            cap = district.get('Cap', 'Huyện')
            if ma_quan_huyen and ten_quan_huyen:
                cursor.execute('''
                    INSERT OR REPLACE INTO districts
                    (ma_quan_huyen, ten_quan_huyen, ten_quan_huyen_normalized, ma_tinh, cap)
                    VALUES (?, ?, ?, ?, ?)
                ''', (ma_quan_huyen, ten_quan_huyen, normalizer.normalize_text(ten_quan_huyen), ma_tinh, cap))
        self.db_manager.conn.commit()

    def _save_communes(self, communes: List[Dict[str, str]], ma_tinh: str, ma_quan_huyen: str):
        from app.data.address_normalizer import ImprovedAddressNormalizer
        normalizer = ImprovedAddressNormalizer(self.db_manager)
        cursor = self.db_manager.conn.cursor()
        for commune in communes:
            ma_phuong_xa = commune.get('MaPhuongXa', commune.get('MaXa', ''))
            ten_phuong_xa = commune.get('TenPhuongXa', commune.get('TenXa', ''))
            cap = commune.get('Cap', 'Xã')
            if ma_phuong_xa and ten_phuong_xa:
                cursor.execute('''
                    INSERT OR REPLACE INTO communes
                    (ma_phuong_xa, ten_phuong_xa, ten_phuong_xa_normalized, ma_quan_huyen, ma_tinh, cap)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (ma_phuong_xa, ten_phuong_xa, normalizer.normalize_text(ten_phuong_xa), ma_quan_huyen, ma_tinh, cap))
        self.db_manager.conn.commit()
