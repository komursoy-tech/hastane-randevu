from flask import Flask, render_template, request, redirect, url_for, jsonify, session
from datetime import datetime
from functools import wraps
import os
import bcrypt
from cryptography.fernet import Fernet

from database.models import db, Poliklinik, Doktor, Hasta, Randevu, Ilac, Recete, ReceteIlac, Kullanici, DenetimIzi
from database.db_nosql import save_lab_result, get_lab_results_by_randevu, _load_data

app = Flask(__name__)
app.secret_key = "hastane_yonetim_gizli_anahtar_super_secret"

# AES-256 Veri Şifreleme Anahtarı
ENCRYPTION_KEY = os.getenv('KVKK_SECRET_KEY', b'u8d8-VqVdD0B7u5Kz0qF3p9O8sA7r1L9tN2mX4vQ6eY=')
cipher = Fernet(ENCRYPTION_KEY)

def sifrele(veri: str) -> str:
    return cipher.encrypt(veri.encode()).decode() if veri else ""

def coz(sifreli_veri: str) -> str:
    try:
        return cipher.decrypt(sifreli_veri.encode()).decode() if sifreli_veri else ""
    except Exception:
        return sifreli_veri

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def check_password(password: str, hashed: str) -> bool:
    if not password or not hashed:
        return False
    # 1. Bcrypt hash kontrolü
    try:
        if hashed.startswith('$2b$') or hashed.startswith('$2a$'):
            return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))
    except Exception:
        pass
    # 2. Düz metin (Plain text) eski şifre fallback kontrolü
    return password == hashed
# Denetim İzi Loglayıcı
def log_islem(islem_turu, detay):
    try:
        yeni_log = DenetimIzi(
            kullanici_adi=session.get('kullanici_adi', 'ANONIM'),
            rol=session.get('rol', 'BILINMIYOR'),
            islem_turu=islem_turu,
            detay=detay,
            ip_adresi=request.remote_addr
        )
        db.session.add(yeni_log)
        db.session.commit()
    except Exception:
        pass

DB_PATH = os.path.join(os.path.dirname(__file__), 'database', 'hospital.db')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', f'sqlite:///{DB_PATH}')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_size': 20,
    'max_overflow': 40,
    'pool_recycle': 3600,
    'pool_pre_ping': True
}

db.init_app(app)

def login_required(roller=None):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                return redirect(url_for('login'))
            if roller and session.get('rol') not in roller:
                if session.get('rol') == 'hasta':
                    return redirect(url_for('sonuclarim'))
                elif session.get('rol') == 'doktor':
                    return redirect(url_for('randevular'))
                else:
                    return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def gecmis_randevulari_guncelle():
    simdi = datetime.now()
    bekleyenler = Randevu.query.filter_by(durum='Bekliyor').all()
    degisti = False
    for r in bekleyenler:
        try:
            r_zamani = datetime.strptime(f"{r.randevu_tarihi} {r.randevu_saati}", '%Y-%m-%d %H:%M')
            if r_zamani <= simdi:
                r.durum = 'Tamamlandı'
                degisti = True
        except ValueError:
            pass
    if degisti:
        db.session.commit()

# ----------------- GİRİŞ & KAYIT -----------------

@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    rol = session.get('rol')
    if rol == 'hasta':
        return redirect(url_for('sonuclarim'))
    elif rol == 'doktor':
        return redirect(url_for('randevular'))
    return redirect(url_for('dashboard'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        girilen_giris = request.form['kullanici_adi'].strip()
        sifre = request.form['sifre'].strip()
        secilen_rol = request.form.get('rol')

        user = None

        if secilen_rol == 'hasta':
            # 1. Doğrudan kullanıcı adı ile ara
            user = Kullanici.query.filter_by(kullanici_adi=girilen_giris, rol='hasta').first()
            
            # 2. Eğer bulunamadıysa TC üzerinden çözerek hastayı ve kullanıcısını bul
            if not user:
                tum_hastalar = Hasta.query.all()
                for h in tum_hastalar:
                    if coz(h.tc_no) == girilen_giris:
                        user = Kullanici.query.filter_by(ilgili_id=h.id, rol='hasta').first()
                        break
        else:
            user = Kullanici.query.filter_by(kullanici_adi=girilen_giris, rol=secilen_rol).first()

        if user and check_password(sifre, user.sifre_hash):
            session['user_id'] = user.id
            session['kullanici_adi'] = user.kullanici_adi
            session['ad_soyad'] = user.ad_soyad
            session['rol'] = user.rol
            session['ilgili_id'] = user.ilgili_id

            log_islem('GIRIS_YAPILDI', f"{user.ad_soyad} sisteme giriş yaptı.")

            if user.rol == 'hasta':
                return redirect(url_for('sonuclarim'))
            elif user.rol == 'doktor':
                return redirect(url_for('randevular'))
            else:
                return redirect(url_for('dashboard'))
        else:
            return render_template('login.html', hata='Geçersiz kullanıcı bilgisi, TC No veya şifre!')
            
    return render_template('login.html')

GUVENLIK_KODLARI = {
    'doktor': 'DOKTOR2026',
    'sekreter': 'SEKRETER2026',
    'yonetici': 'YONETICI2026'
}

@app.route('/register', methods=['GET', 'POST'])
def register():
    poliklinikler = Poliklinik.query.all()
    if request.method == 'POST':
        rol = request.form.get('rol', 'hasta')
        kullanici_adi = request.form['kullanici_adi'].strip()
        ad_soyad = request.form['ad_soyad'].strip()
        sifre = request.form['sifre'].strip()

        if rol in GUVENLIK_KODLARI:
            girilen_kod = request.form.get('guvenlik_kodu', '').strip()
            if girilen_kod != GUVENLIK_KODLARI[rol]:
                return render_template('register.html', poliklinikler=poliklinikler, hata=f'Hatalı {rol.upper()} kurum yetki kodu!')

        ilgili_id = None
        if rol == 'hasta':
            if not (kullanici_adi.isdigit() and len(kullanici_adi) == 11):
                return render_template('register.html', poliklinikler=poliklinikler, hata='Hasta TC No tam 11 haneli sayı olmalıdır!')
            
            telefon = request.form.get('telefon', '').strip()
            kan_grubu = request.form.get('kan_grubu', 'Bilinmiyor')
            
            if not telefon:
                return render_template('register.html', poliklinikler=poliklinikler, hata='Lütfen geçerli bir telefon numarası giriniz!')

            # Hem TC hem Telefon benzersizlik kontrolü
            tum_hastalar = Hasta.query.all()
            for h in tum_hastalar:
                if coz(h.tc_no) == kullanici_adi:
                    return render_template('register.html', poliklinikler=poliklinikler, hata='Bu T.C. Kimlik Numarası ile kayıtlı bir hasta zaten mevcut!')
                if coz(h.telefon) == telefon:
                    return render_template('register.html', poliklinikler=poliklinikler, hata='Bu telefon numarası ile kayıtlı bir hesap zaten mevcut!')

            # Önce hasta profilini ekle
            hasta = Hasta(tc_no=sifrele(kullanici_adi), ad_soyad=ad_soyad, telefon=sifrele(telefon), kan_grubu=kan_grubu)
            db.session.add(hasta)
            db.session.flush()
            ilgili_id = hasta.id

        elif rol == 'doktor':
            unvan = request.form.get('unvan', 'Uzm. Dr.')
            poliklinik_id = request.form.get('poliklinik_id')
            doktor = Doktor(poliklinik_id=poliklinik_id, ad_soyad=ad_soyad, unvan=unvan)
            db.session.add(doktor)
            db.session.flush()
            ilgili_id = doktor.id

        # Kullanıcı hesabını oluştur ve garanti bağla
        hashed = hash_password(sifre)
        yeni_user = Kullanici(kullanici_adi=kullanici_adi, sifre_hash=hashed, ad_soyad=ad_soyad, rol=rol, ilgili_id=ilgili_id)
        db.session.add(yeni_user)
        db.session.commit()

        log_islem('KAYIT_OLUNDU', f"Yeni {rol} hesabı açıldı: {ad_soyad}")
        return "<script>alert('Hesabınız başarıyla oluşturuldu! Şimdi giriş yapabilirsiniz.'); window.location.href='/login';</script>"

    return render_template('register.html', poliklinikler=poliklinikler)

@app.route('/logout')
def logout():
    log_islem('CIKIS_YAPILDI', f"{session.get('ad_soyad')} çıkış yaptı.")
    session.clear()
    return redirect(url_for('login'))

# ----------------- PANEL ROTALARI -----------------

@app.route('/dashboard')
@login_required(roller=['yonetici', 'sekreter'])
def dashboard():
    gecmis_randevulari_guncelle()
    # Hastaları TC bazlı tekilleştirerek say
    tum_hastalar = Hasta.query.all()
    tekil_tc_listesi = set([coz(h.tc_no) for h in tum_hastalar if h.tc_no])
    toplam_hasta = len(tekil_tc_listesi)
    
    bekleyen_randevu = Randevu.query.filter_by(durum='Bekliyor').count()
    doktor_sayisi = Doktor.query.count()
    poliklinik_sayisi = Poliklinik.query.count()
    return render_template('dashboard.html', hasta_sayisi=toplam_hasta, randevu_sayisi=bekleyen_randevu, doktor_sayisi=doktor_sayisi, poliklinik_sayisi=poliklinik_sayisi)

@app.route('/randevular')
@login_required(roller=['yonetici', 'sekreter', 'doktor'])
def randevular():
    gecmis_randevulari_guncelle()
    
    if session.get('rol') == 'doktor':
        doktor_id = session.get('ilgili_id')
        kayitlar = Randevu.query.filter_by(doktor_id=doktor_id).order_by(Randevu.randevu_tarihi.desc(), Randevu.randevu_saati.desc()).all()
    else:
        kayitlar = Randevu.query.order_by(Randevu.randevu_tarihi.desc(), Randevu.randevu_saati.desc()).all()
        
    liste = []
    for r in kayitlar:
        # Hasta veya Doktor silinmişse çökmemesi için güvenli kontroller:
        hasta_adi = r.hasta.ad_soyad if r.hasta else "Silinmiş / Bilinmeyen Hasta"
        tc_no = coz(r.hasta.tc_no) if r.hasta else "-"
        telefon = coz(r.hasta.telefon) if r.hasta else "-"
        
        doktor_adi = r.doktor.ad_soyad if r.doktor else "Atanmamış Doktor"
        unvan = r.doktor.unvan if r.doktor else ""
        poliklinik_adi = r.doktor.poliklinik.poliklinik_adi if (r.doktor and r.doktor.poliklinik) else "Genel Poliklinik"

        liste.append({
            'id': r.id,
            'hasta_adi': hasta_adi,
            'tc_no': tc_no,
            'telefon': telefon,
            'doktor_adi': doktor_adi,
            'unvan': unvan,
            'poliklinik_adi': poliklinik_adi,
            'randevu_tarihi': r.randevu_tarihi,
            'randevu_saati': r.randevu_saati,
            'durum': r.durum
        })
    
    return render_template('randevular.html', randevular=liste)

@app.route('/randevu_iptal/<int:randevu_id>', methods=['POST', 'GET'])
@login_required(roller=['yonetici', 'sekreter', 'hasta'])
def randevu_iptal(randevu_id):
    r = Randevu.query.get_or_404(randevu_id)
    r.durum = 'İptal'
    db.session.commit()
    log_islem('RANDEVU_IPTAL', f"Randevu #{randevu_id} iptal edildi.")
    if session.get('rol') == 'hasta':
        return redirect(url_for('sonuclarim'))
    return redirect(url_for('randevular'))

@app.route('/yeni_randevu')
@login_required(roller=['yonetici', 'sekreter', 'hasta'])
def yeni_randevu():
    poliklinikler = Poliklinik.query.all()
    hasta_bilgisi = None
    
    if session.get('rol') == 'hasta':
        # Kullanıcının bağlı olduğu hastayı bul
        u_id = session.get('user_id')
        user = Kullanici.query.get(u_id)
        if user and user.ilgili_id:
            h = Hasta.query.get(user.ilgili_id)
            if h:
                hasta_bilgisi = {
                    'tc_no': coz(h.tc_no),
                    'ad_soyad': h.ad_soyad,
                    'telefon': coz(h.telefon),
                    'kan_grubu': h.kan_grubu
                }

    varsayilan_tarih = datetime.now().strftime('2026-%m-%d')
    return render_template('yeni_randevu.html', poliklinikler=poliklinikler, varsayilan_tarih=varsayilan_tarih, hasta_bilgisi=hasta_bilgisi)
@app.route('/api/doktorlar/<int:poliklinik_id>')
def api_doktorlar(poliklinik_id):
    doktorlar = Doktor.query.filter_by(poliklinik_id=poliklinik_id).all()
    return jsonify([{"id": d.id, "isim": f"{d.unvan} {d.ad_soyad}"} for d in doktorlar])

# Doktorun seçilen tarihteki dolu saatlerini dönen API
@app.route('/api/dolu_saatler')
def api_dolu_saatler():
    doktor_id = request.args.get('doktor_id', type=int)
    tarih = request.args.get('tarih')

    if not doktor_id or not tarih:
        return jsonify({"dolu_saatler": []})

    randevular = Randevu.query.filter(
        Randevu.doktor_id == doktor_id,
        Randevu.randevu_tarihi == tarih,
        Randevu.durum != 'İptal'
    ).all()

    dolu_liste = [r.randevu_saati for r in randevular]
    return jsonify({"dolu_saatler": dolu_liste})

@app.route('/randevu_ekle', methods=['POST'])
@login_required(roller=['yonetici', 'sekreter', 'hasta'])
def randevu_ekle():
    doktor_id = int(request.form['doktor_id'])
    randevu_tarihi = request.form['randevu_tarihi']
    randevu_saati = request.form['randevu_saati']

    # 1. Doktor Randevu Çakışma Kontrolü
    yeni_zaman = datetime.strptime(f"{randevu_tarihi} {randevu_saati}", '%Y-%m-%d %H:%M')
    mevcutlar = Randevu.query.filter(Randevu.doktor_id == doktor_id, Randevu.randevu_tarihi == randevu_tarihi, Randevu.durum != 'İptal').all()

    for r in mevcutlar:
        eski_zaman = datetime.strptime(f"{r.randevu_tarihi} {r.randevu_saati}", '%Y-%m-%d %H:%M')
        if abs((yeni_zaman - eski_zaman).total_seconds() / 60) < 20:
            return f"<script>alert('Doktorun bu saatte veya çok yakın bir saatte randevusu mevcut! ({r.randevu_saati})'); window.history.back();</script>"

    # 2. Hasta Belirleme Mantığı
    if session.get('rol') == 'hasta':
        user = Kullanici.query.get(session.get('user_id'))
        if user and user.ilgili_id:
            hasta = Hasta.query.get(user.ilgili_id)
        else:
            tum_hastalar = Hasta.query.all()
            hasta = next((h for h in tum_hastalar if coz(h.tc_no) == session.get('kullanici_adi')), None)
            
        if not hasta:
            return "<script>alert('Hasta profiliniz bulunamadı!'); window.history.back();</script>"
        hasta_id = hasta.id

    else:
        # SEKRETER VEYA YÖNETİCİ GİRİŞİ: Kayıtlı olmayan TC'ye randevu verilmez!
        tc_no = request.form.get('tc_no', '').strip()
        if not (tc_no.isdigit() and len(tc_no) == 11):
            return "<script>alert('Geçerli 11 haneli bir T.C. Kimlik Numarası giriniz!'); window.history.back();</script>"

        tum_hastalar = Hasta.query.all()
        hasta = next((h for h in tum_hastalar if coz(h.tc_no) == tc_no), None)

        if not hasta:
            # Kayıtlı değilse HATA ver ve durdur!
            return "<script>alert('HATA: Bu T.C. Kimlik Numarası sistemde kayıtlı değildir! Randevu oluşturulabilmesi için hastanın öncelikle kayıt olması gerekmektedir.'); window.history.back();</script>"
        
        hasta_id = hasta.id

    # Randevuyu Oluştur
    yeni_randevu = Randevu(
        hasta_id=hasta_id,
        doktor_id=doktor_id,
        randevu_tarihi=randevu_tarihi,
        randevu_saati=randevu_saati,
        durum='Bekliyor'
    )
    db.session.add(yeni_randevu)
    db.session.commit()
    
    log_islem('RANDEVU_OLUSTURULDU', f"Hasta ID: {hasta_id}, Doktor ID: {doktor_id}, Tarih: {randevu_tarihi} {randevu_saati}")

    if session.get('rol') == 'hasta':
        return redirect(url_for('sonuclarim'))
    return redirect(url_for('randevular'))

# Sekreter/Yönetici için TC girildiğinde hasta bilgisini anlık doğrulayıp getiren API
@app.route('/api/hasta_sorgula/<string:tc_no>')
@login_required(roller=['yonetici', 'sekreter'])
def api_hasta_sorgula(tc_no):
    tum_hastalar = Hasta.query.all()
    hasta = next((h for h in tum_hastalar if coz(h.tc_no) == tc_no), None)
    if hasta:
        return jsonify({
            'bulundu': True,
            'ad_soyad': hasta.ad_soyad,
            'telefon': coz(hasta.telefon),
            'kan_grubu': hasta.kan_grubu
        })
    return jsonify({'bulundu': False})

@app.route('/muayene/<int:randevu_id>')
@login_required(roller=['yonetici', 'doktor'])
def muayene(randevu_id):
    r = Randevu.query.get_or_404(randevu_id)
    if session.get('rol') == 'doktor' and r.doktor_id != session.get('ilgili_id'):
        return "<script>alert('Sadece kendi randevularınızın muayenesine girebilirsiniz!'); window.history.back();</script>"
        
    ilaclar = Ilac.query.all()
    kayitli_recete = None
    if r.recete and r.recete.ilac_kalemleri:
        kalem = r.recete.ilac_kalemleri[0]
        kayitli_recete = {
            'id': r.recete.id,
            'tani': r.recete.tani,
            'olusturma_tarihi': r.recete.olusturma_tarihi,
            'ilac_adi': kalem.ilac.ilac_adi,
            'kullanim_sekli': kalem.kullanim_sekli
        }

    lab_sonuclari = get_lab_results_by_randevu(randevu_id)
    detay = {
        'randevu_id': r.id,
        'hasta_adi': r.hasta.ad_soyad,
        'tc_no': coz(r.hasta.tc_no),
        'doktor_adi': r.doktor.ad_soyad,
        'randevu_tarihi': r.randevu_tarihi
    }
    return render_template('muayene_detay.html', detay=detay, ilaclar=ilaclar, lab_sonuclari=lab_sonuclari, tahlil_var_mi=len(lab_sonuclari)>0, kayitli_recete=kayitli_recete)

@app.route('/tahlil_kaydet/<int:randevu_id>', methods=['POST'])
@login_required(roller=['yonetici', 'doktor'])
def tahlil_kaydet(randevu_id):
    if len(get_lab_results_by_randevu(randevu_id)) > 0:
        return "<script>alert('Bu randevu için zaten bir tahlil kaydedilmiş!'); window.history.back();</script>"

    test_tipi = request.form['test_tipi']
    parametre_adlari = request.form.getlist('parametre_adi[]')
    parametre_degerleri = request.form.getlist('parametre_degeri[]')
    doktor_yorumu = request.form.get('doktor_yorumu', '')

    save_lab_result(randevu_id, test_tipi, dict(zip(parametre_adlari, parametre_degerleri)), doktor_yorumu)
    log_islem('TAHLIL_EKLENDI', f"Randevu #{randevu_id} için {test_tipi} tahlili eklendi.")
    return redirect(url_for('muayene', randevu_id=randevu_id))

@app.route('/recete_kaydet/<int:randevu_id>', methods=['POST'])
@login_required(roller=['yonetici', 'doktor'])
def recete_kaydet(randevu_id):
    r = Randevu.query.get_or_404(randevu_id)
    yeni_recete = Recete(randevu_id=randevu_id, tani=request.form['tani'], olusturma_tarihi=datetime.now().strftime('%Y-%m-%d %H:%M'))
    db.session.add(yeni_recete)
    db.session.flush()

    kalem = ReceteIlac(recete_id=yeni_recete.id, ilac_id=int(request.form['ilac_id']), kullanim_sekli=request.form['kullanim_sekli'], adet=1)
    db.session.add(kalem)
    r.durum = 'Tamamlandı'
    db.session.commit()
    
    log_islem('RECETE_YAZILDI', f"Randevu #{randevu_id} için reçete yazıldı. Tanı: {yeni_recete.tani}")
    return redirect(url_for('muayene', randevu_id=randevu_id))

@app.route('/denetim_izleri')
@login_required(roller=['yonetici'])
def denetim_izleri():
    loglar = DenetimIzi.query.order_by(DenetimIzi.tarih.desc()).limit(100).all()
    return render_template('denetim_izleri.html', loglar=loglar)

@app.route('/yonetim', methods=['GET', 'POST'])
@login_required(roller=['yonetici'])
def yonetim():
    if request.method == 'POST':
        islem = request.form.get('islem')
        if islem == 'poliklinik_ekle':
            db.session.add(Poliklinik(poliklinik_adi=request.form['poliklinik_adi'], kat=int(request.form['kat'])))
            db.session.commit()
        elif islem == 'doktor_ekle':
            doc = Doktor(poliklinik_id=int(request.form['poliklinik_id']), ad_soyad=request.form['ad_soyad'], unvan=request.form['unvan'])
            db.session.add(doc)
            db.session.flush()
            db.session.add(Kullanici(kullanici_adi=request.form['kullanici_adi'], sifre_hash=hash_password(request.form['sifre']), ad_soyad=f"{doc.unvan} {doc.ad_soyad}", rol='doktor', ilgili_id=doc.id))
            db.session.commit()
        return redirect(url_for('yonetim'))

    return render_template('yonetim.html', poliklinikler=Poliklinik.query.all(), doktorlar=Doktor.query.all())

@app.route('/sonuclarim')
@login_required(roller=['hasta'])
def sonuclarim():
    hasta_id = session.get('ilgili_id')
    randevular = Randevu.query.filter_by(hasta_id=hasta_id).order_by(Randevu.randevu_tarihi.desc()).all()
    
    r_listesi = [{
        'id': r.id,
        'randevu_tarihi': r.randevu_tarihi,
        'randevu_saati': r.randevu_saati,
        'durum': r.durum,
        'doktor_adi': r.doktor.ad_soyad,
        'unvan': r.doktor.unvan,
        'poliklinik_adi': r.doktor.poliklinik.poliklinik_adi
    } for r in randevular]
    
    receteler = []
    for r in randevular:
        if r.recete and r.recete.ilac_kalemleri:
            kalem = r.recete.ilac_kalemleri[0]
            receteler.append({
                'id': r.recete.id,
                'randevu_id': r.id,
                'tani': r.recete.tani,
                'olusturma_tarihi': r.recete.olusturma_tarihi,
                'ilac_adi': kalem.ilac.ilac_adi,
                'kullanim_sekli': kalem.kullanim_sekli,
                'doktor_adi': r.doktor.ad_soyad,
                'unvan': r.doktor.unvan
            })

    tum_tahliller = _load_data()
    r_idler = [r.id for r in randevular]
    hasta_tahlilleri = [t for t in tum_tahliller if t.get('randevu_id') in r_idler]
    
    return render_template('hasta_sonuclarim.html', randevular=r_listesi, receteler=receteler, tahliller=hasta_tahlilleri)

@app.route('/tahlil_raporu')
@login_required(roller=['yonetici', 'sekreter'])
def tahlil_raporu():
    return render_template('tahlil_raporu.html', tahliller=_load_data())

@app.route('/receteler')
@login_required(roller=['yonetici', 'sekreter'])
def receteler():
    tum_receteler = Recete.query.order_by(Recete.olusturma_tarihi.desc()).all()
    liste = []
    for rec in tum_receteler:
        # Reçetenin randevusu, hastası veya doktoru silinmişse çökmemesi için güvenli kontroller:
        randevu = rec.randevu
        hasta = randevu.hasta if randevu else None
        doktor = randevu.doktor if randevu else None
        
        hasta_adi = hasta.ad_soyad if hasta else "Bilinmeyen / Silinmiş Hasta"
        tc_no = coz(hasta.tc_no) if hasta else "-"
        doktor_adi = doktor.ad_soyad if doktor else "Bilinmeyen Hekim"
        unvan = doktor.unvan if doktor else ""
        
        kalem = rec.ilac_kalemleri[0] if rec.ilac_kalemleri else None
        ilac_adi = kalem.ilac.ilac_adi if (kalem and kalem.ilac) else "Belirtilmemiş İlaç"
        kullanim_sekli = kalem.kullanim_sekli if kalem else "-"

        liste.append({
            'id': rec.id,
            'randevu_id': rec.randevu_id,
            'tani': rec.tani,
            'olusturma_tarihi': rec.olusturma_tarihi,
            'hasta_adi': hasta_adi,
            'tc_no': tc_no,
            'doktor_adi': doktor_adi,
            'unvan': unvan,
            'ilac_adi': ilac_adi,
            'kullanim_sekli': kullanim_sekli
        })
    return render_template('receteler.html', receteler=liste)

@app.route('/recete_yazdir/<int:randevu_id>')
@login_required()
def recete_yazdir(randevu_id):
    r = Randevu.query.get_or_404(randevu_id)
    if not r.recete or not r.recete.ilac_kalemleri:
        return "<script>alert('Reçete bulunamadı!'); window.history.back();</script>"
    kalem = r.recete.ilac_kalemleri[0]
    recete_bilgisi = {
        'recete_no': r.recete.id,
        'tani': r.recete.tani,
        'olusturma_tarihi': r.recete.olusturma_tarihi,
        'hasta_adi': r.hasta.ad_soyad,
        'tc_no': coz(r.hasta.tc_no),
        'kan_grubu': r.hasta.kan_grubu,
        'doktor_adi': r.doktor.ad_soyad,
        'unvan': r.doktor.unvan,
        'poliklinik_adi': r.doktor.poliklinik.poliklinik_adi,
        'ilac_adi': kalem.ilac.ilac_adi,
        'etken_madde': kalem.ilac.etken_madde,
        'kullanim_sekli': kalem.kullanim_sekli,
        'adet': kalem.adet
    }
    return render_template('pdf_recete.html', recete=recete_bilgisi)

@app.route('/tahlil_yazdir/<int:randevu_id>')
@login_required()
def tahlil_yazdir(randevu_id):
    r = Randevu.query.get_or_404(randevu_id)
    
    # Hasta veya doktor nesneleri için güvenli kontroller:
    hasta_adi = r.hasta.ad_soyad if r.hasta else "Bilinmeyen Hasta"
    tc_no = coz(r.hasta.tc_no) if r.hasta else "-"
    kan_grubu = r.hasta.kan_grubu if r.hasta else "Bilinmiyor"
    
    doktor_adi = r.doktor.ad_soyad if r.doktor else "Yetkili Hekim"
    unvan = r.doktor.unvan if r.doktor else ""
    poliklinik_adi = r.doktor.poliklinik.poliklinik_adi if (r.doktor and r.doktor.poliklinik) else "Laboratuvar Birimi"

    info = {
        'hasta_adi': hasta_adi,
        'tc_no': tc_no,
        'kan_grubu': kan_grubu,
        'doktor_adi': doktor_adi,
        'unvan': unvan,
        'poliklinik_adi': poliklinik_adi,
        'randevu_tarihi': r.randevu_tarihi
    }

    # NoSQL/JSON deposundan sonuçları çekiyoruz
    tahliller = get_lab_results_by_randevu(int(randevu_id))
    
    if not tahliller:
        return "<script>alert('Bu randevuya ait laboratuvar tahlil sonucu bulunamadı!'); window.history.back();</script>"
        
    return render_template('pdf_tahlil.html', info=info, tahliller=tahliller, randevu_id=randevu_id)
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)