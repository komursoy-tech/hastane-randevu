from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Poliklinik(db.Model):
    __tablename__ = 'poliklinikler'
    id = db.Column(db.Integer, primary_key=True)
    poliklinik_adi = db.Column(db.String(100), nullable=False)
    kat = db.Column(db.Integer, nullable=False)
    
    doktorlar = db.relationship('Doktor', backref='poliklinik', lazy=True)

class Doktor(db.Model):
    __tablename__ = 'doktorlar'
    id = db.Column(db.Integer, primary_key=True)
    poliklinik_id = db.Column(db.Integer, db.ForeignKey('poliklinikler.id'), nullable=False, index=True)
    ad_soyad = db.Column(db.String(100), nullable=False)
    unvan = db.Column(db.String(50), nullable=False)
    
    randevular = db.relationship('Randevu', backref='doktor', lazy=True)

class Hasta(db.Model):
    __tablename__ = 'hastalar'
    id = db.Column(db.Integer, primary_key=True)
    tc_no = db.Column(db.String(255), unique=True, nullable=False, index=True) # AES-256 ile şifreli
    ad_soyad = db.Column(db.String(100), nullable=False)
    telefon = db.Column(db.String(255), nullable=False) # AES-256 ile şifreli
    kan_grubu = db.Column(db.String(20), default='Bilinmiyor')
    
    randevular = db.relationship('Randevu', backref='hasta', lazy=True)

class Randevu(db.Model):
    __tablename__ = 'randevular'
    id = db.Column(db.Integer, primary_key=True)
    hasta_id = db.Column(db.Integer, db.ForeignKey('hastalar.id'), nullable=False, index=True)
    doktor_id = db.Column(db.Integer, db.ForeignKey('doktorlar.id'), nullable=False, index=True)
    randevu_tarihi = db.Column(db.String(10), nullable=False, index=True)
    randevu_saati = db.Column(db.String(5), nullable=False)
    durum = db.Column(db.String(20), default='Bekliyor', index=True)
    
    recete = db.relationship('Recete', backref='randevu', uselist=False, lazy=True)

class Ilac(db.Model):
    __tablename__ = 'ilaclar'
    id = db.Column(db.Integer, primary_key=True)
    ilac_adi = db.Column(db.String(100), nullable=False)
    etken_madde = db.Column(db.String(100))
    dozaj_tipi = db.Column(db.String(50))

class Recete(db.Model):
    __tablename__ = 'receteler'
    id = db.Column(db.Integer, primary_key=True)
    randevu_id = db.Column(db.Integer, db.ForeignKey('randevular.id'), unique=True, nullable=False, index=True)
    tani = db.Column(db.String(255), nullable=False)
    olusturma_tarihi = db.Column(db.String(20), nullable=False)
    
    ilac_kalemleri = db.relationship('ReceteIlac', backref='recete', lazy=True)

class ReceteIlac(db.Model):
    __tablename__ = 'recete_ilaclar'
    id = db.Column(db.Integer, primary_key=True)
    recete_id = db.Column(db.Integer, db.ForeignKey('receteler.id'), nullable=False, index=True)
    ilac_id = db.Column(db.Integer, db.ForeignKey('ilaclar.id'), nullable=False)
    kullanim_sekli = db.Column(db.String(150), nullable=False)
    adet = db.Column(db.Integer, default=1)
    
    ilac = db.relationship('Ilac')

class Kullanici(db.Model):
    __tablename__ = 'kullanicilar'
    id = db.Column(db.Integer, primary_key=True)
    kullanici_adi = db.Column(db.String(50), unique=True, nullable=False, index=True)
    sifre_hash = db.Column(db.String(255), nullable=False) # Bcrypt hash
    ad_soyad = db.Column(db.String(100), nullable=False)
    rol = db.Column(db.String(20), nullable=False, index=True)
    ilgili_id = db.Column(db.Integer, nullable=True)

# KVKK Denetim İzi (Audit Log) Tablosu
class DenetimIzi(db.Model):
    __tablename__ = 'denetim_izleri'
    id = db.Column(db.Integer, primary_key=True)
    kullanici_adi = db.Column(db.String(50), nullable=False)
    rol = db.Column(db.String(20), nullable=False)
    islem_turu = db.Column(db.String(100), nullable=False) # Örn: 'REÇETE_YAZILDI', 'TAHLİL_EKLENDİ'
    detay = db.Column(db.Text, nullable=False)
    ip_adresi = db.Column(db.String(50))
    tarih = db.Column(db.DateTime, default=datetime.utcnow, index=True)