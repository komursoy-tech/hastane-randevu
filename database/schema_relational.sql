CREATE TABLE IF NOT EXISTS poliklinikler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    poliklinik_adi TEXT NOT NULL,
    kat INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS doktorlar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    poliklinik_id INTEGER NOT NULL,
    ad_soyad TEXT NOT NULL,
    unvan TEXT NOT NULL,
    FOREIGN KEY (poliklinik_id) REFERENCES poliklinikler (id)
);

CREATE TABLE IF NOT EXISTS hastalar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tc_no TEXT UNIQUE NOT NULL,
    ad_soyad TEXT NOT NULL,
    telefon TEXT NOT NULL,
    kan_grubu TEXT
);

CREATE TABLE IF NOT EXISTS randevular (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hasta_id INTEGER NOT NULL,
    doktor_id INTEGER NOT NULL,
    randevu_tarihi TEXT NOT NULL,
    randevu_saati TEXT NOT NULL,
    durum TEXT DEFAULT 'Bekliyor',
    FOREIGN KEY (hasta_id) REFERENCES hastalar (id),
    FOREIGN KEY (doktor_id) REFERENCES doktorlar (id)
);

CREATE TABLE IF NOT EXISTS ilaclar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ilac_adi TEXT NOT NULL,
    etken_madde TEXT,
    dozaj_tipi TEXT
);

CREATE TABLE IF NOT EXISTS receteler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    randevu_id INTEGER UNIQUE NOT NULL,
    tani TEXT NOT NULL,
    olusturma_tarihi TEXT NOT NULL,
    FOREIGN KEY (randevu_id) REFERENCES randevular (id)
);

CREATE TABLE IF NOT EXISTS recete_ilaclar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recete_id INTEGER NOT NULL,
    ilac_id INTEGER NOT NULL,
    kullanim_sekli TEXT NOT NULL,
    adet INTEGER DEFAULT 1,
    FOREIGN KEY (recete_id) REFERENCES receteler (id),
    FOREIGN KEY (ilac_id) REFERENCES ilaclar (id)
);
CREATE TABLE IF NOT EXISTS kullanicilar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kullanici_adi TEXT UNIQUE NOT NULL,
    sifre TEXT NOT NULL,
    ad_soyad TEXT NOT NULL,
    rol TEXT NOT NULL, -- 'admin', 'doktor', 'hasta'
    ilgili_id INTEGER -- Doktor ise doktorlar.id, Hasta ise hastalar.id
);