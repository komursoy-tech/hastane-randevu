import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import app, hash_password, sifrele
from database.models import db, Poliklinik, Doktor, Ilac, Kullanici, Hasta

def init_db():
    with app.app_context():
        db.create_all()

        if Poliklinik.query.count() == 0:
            poliklinikler = [
                Poliklinik(poliklinik_adi='Dahiliye (İç Hastalıkları)', kat=1),
                Poliklinik(poliklinik_adi='Kardiyoloji', kat=2),
                Poliklinik(poliklinik_adi='Göz Hastalıkları', kat=1),
                Poliklinik(poliklinik_adi='Nöroloji', kat=3),
                Poliklinik(poliklinik_adi='Ortopedi', kat=2)
            ]
            db.session.bulk_save_objects(poliklinikler)
            db.session.commit()

        if Doktor.query.count() == 0:
            dahiliye = Poliklinik.query.filter_by(poliklinik_adi='Dahiliye (İç Hastalıkları)').first()
            kardiyo = Poliklinik.query.filter_by(poliklinik_adi='Kardiyoloji').first()
            goz = Poliklinik.query.filter_by(poliklinik_adi='Göz Hastalıkları').first()
            noroloji = Poliklinik.query.filter_by(poliklinik_adi='Nöroloji').first()
            ortopedi = Poliklinik.query.filter_by(poliklinik_adi='Ortopedi').first()

            doktorlar = [
                Doktor(poliklinik_id=dahiliye.id, ad_soyad='Ahmet Yılmaz', unvan='Uzm. Dr.'),
                Doktor(poliklinik_id=dahiliye.id, ad_soyad='Zeynep Kaya', unvan='Prof. Dr.'),
                Doktor(poliklinik_id=kardiyo.id, ad_soyad='Mehmet Demir', unvan='Doç. Dr.'),
                Doktor(poliklinik_id=goz.id, ad_soyad='Elif Çelik', unvan='Op. Dr.'),
                Doktor(poliklinik_id=noroloji.id, ad_soyad='Can Aksoy', unvan='Uzm. Dr.'),
                Doktor(poliklinik_id=ortopedi.id, ad_soyad='Burak Şahin', unvan='Op. Dr.')
            ]
            db.session.bulk_save_objects(doktorlar)
            db.session.commit()

        if Ilac.query.count() == 0:
            ilaclar = [
                Ilac(ilac_adi='Parol 500mg', etken_madde='Parasetamol', dozaj_tipi='Tablet'),
                Ilac(ilac_adi='Augmentin 1000mg', etken_madde='Amoksisilin', dozaj_tipi='Film Tablet'),
                Ilac(ilac_adi='Coraspin 100mg', etken_madde='Asetilsalisilik Asit', dozaj_tipi='Tablet'),
                Ilac(ilac_adi='Nexium 40mg', etken_madde='Esomeprazol', dozaj_tipi='Kapsül')
            ]
            db.session.bulk_save_objects(ilaclar)
            db.session.commit()

        # Bcrypt ile şifrelenmiş varsayılan kullanıcılar
        Kullanici.query.delete()
        db.session.add(Kullanici(kullanici_adi='yonetici', sifre_hash=hash_password('yonetici123'), ad_soyad='Hastane Müdürü', rol='yonetici'))
        db.session.add(Kullanici(kullanici_adi='sekreter', sifre_hash=hash_password('sekreter123'), ad_soyad='Danışma Asistanı', rol='sekreter'))
        
        tum_doktorlar = Doktor.query.all()
        for idx, doc in enumerate(tum_doktorlar, start=1):
            db.session.add(Kullanici(kullanici_adi=f'doktor{idx}', sifre_hash=hash_password('doktor123'), ad_soyad=f"{doc.unvan} {doc.ad_soyad}", rol='doktor', ilgili_id=doc.id))

        if Hasta.query.count() == 0:
            sifreli_tc = sifrele('11111111110')
            sifreli_tel = sifrele('05551112233')
            ornek_hasta = Hasta(tc_no=sifreli_tc, ad_soyad='Ayşe Demir', telefon=sifreli_tel, kan_grubu='A Rh(+)')
            db.session.add(ornek_hasta)
            db.session.flush()
            db.session.add(Kullanici(kullanici_adi='11111111110', sifre_hash=hash_password('hasta123'), ad_soyad='Ayşe Demir', rol='hasta', ilgili_id=ornek_hasta.id))

        db.session.commit()
        print("2. Adım Başarılı: Bcrypt Şifreleme, AES-256 KVKK Koruması ve Audit Log Kuruldu!")

if __name__ == '__main__':
    init_db()