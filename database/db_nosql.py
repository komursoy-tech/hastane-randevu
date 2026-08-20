import os
import json

# İleride MongoDB Connection String vermek için (Örn: os.getenv('MONGO_URI', 'mongodb://localhost:27017/'))
MONGO_URI = os.getenv('MONGO_URI', None)
USE_MONGO = False

try:
    if MONGO_URI:
        from pymongo import MongoClient
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=2000)
        db_mongo = client['hastane_nosql_db']
        lab_col = db_mongo['lab_records']
        # Randevu ID üzerinde NoSQL İndeksi açıyoruz
        lab_col.create_index("randevu_id")
        USE_MONGO = True
except Exception:
    USE_MONGO = False

NOSQL_FILE = os.path.join(os.path.dirname(__file__), 'lab_records.json')

def _load_data():
    if USE_MONGO:
        return list(lab_col.find({}, {'_id': 0}))
    if not os.path.exists(NOSQL_FILE):
        return []
    with open(NOSQL_FILE, 'r', encoding='utf-8') as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []

def _save_data(data):
    with open(NOSQL_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

def save_lab_result(randevu_id, test_tipi, parametreler_dict, doktor_yorumu):
    kayit = {
        "randevu_id": int(randevu_id),
        "test_tipi": test_tipi,
        "parametreler": parametreler_dict,
        "doktor_yorumu": doktor_yorumu
    }
    if USE_MONGO:
        lab_col.insert_one(kayit.copy())
    else:
        data = _load_data()
        kayit["id"] = len(data) + 1
        data.append(kayit)
        _save_data(data)
    return kayit

def get_lab_results_by_randevu(randevu_id):
    if USE_MONGO:
        return list(lab_col.find({"randevu_id": int(randevu_id)}, {'_id': 0}))
    data = _load_data()
    return [item for item in data if item.get("randevu_id") == int(randevu_id)]