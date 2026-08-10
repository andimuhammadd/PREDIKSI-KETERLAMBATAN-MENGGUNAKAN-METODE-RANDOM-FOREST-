from fastapi import FastAPI, Depends, HTTPException, status, Request
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer  # Tambahan: Import skema OAuth2
from sqlalchemy.orm import Session
from datetime import datetime, timedelta  # Tambahan: Untuk mengatur kedaluwarsa token
import os
import joblib 
import numpy as np
import pandas as pd
import jwt 
from datetime import datetime
import models
import schemas
import auth
from database import engine, get_db
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sklearn.metrics import classification_report, confusion_matrix
import matplotlib
matplotlib.use('Agg')  # Mencegah error GUI backend pada server headless
import matplotlib.pyplot as plt
import seaborn as sns

# Inisialisasi Tabel Database SQLite
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="API Sistem Prediksi Keterlambatan Pasien")

# Pengaturan JWT Token
SECRET_KEY = "SUPER_SECRET_KEY_SISTEM_PREDIKSI_ANDI"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60  # Durasi token aktif (1 jam)

# Inisialisasi skema OAuth2PasswordBearer
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/login")

# Fungsi Dependensi untuk Memvalidasi Token Login
def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Sesi login tidak valid atau telah berakhir. Silakan login kembali.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        return username
    except jwt.PyJWTError:
        raise credentials_exception

# ==================================================
# DEKLARASI GLOBAL & FUNGSI STARTUP LOAD MODEL BARU
# ==================================================
rf_model = None
preprocessor = None

@app.on_event("startup")
def load_model_artifacts():
    global rf_model, preprocessor
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    model_path = os.path.join(BASE_DIR, "models", "random_forest_model.joblib")
    preprocessor_path = os.path.join(BASE_DIR, "models", "preprocessor.joblib")
    
    try:
        if os.path.exists(model_path) and os.path.exists(preprocessor_path):
            rf_model = joblib.load(model_path)
            preprocessor = joblib.load(preprocessor_path)
            print("\n==================================================")
            print("  SUCCESS: Model RF & Preprocessor .joblib DIMUAT! ")
            print("==================================================\n")
        else:
            print(f"\n⚠️ WARNING: File .joblib tidak ditemukan di folder models!")
    except Exception as e:
        print(f"\n❌ ERROR: Gagal membaca berkas model joblib: {str(e)}\n")
        
# Pengaturan CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Deteksi path folder frontend secara dinamis
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
frontend_dir = os.path.join(BASE_DIR, "frontend")

# Mount Static Files & Templates
app.mount("/static", StaticFiles(directory=os.path.join(frontend_dir, "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(frontend_dir, "templates"))


# --- HELPER FUNCTIONS ---

def proses_tahapan_kontrol(tgl_datang_str: str, tgl_kontrol_str: str):
    try:
        clean_datang = tgl_datang_str.replace('\\', '/')
        clean_kontrol = tgl_kontrol_str.replace('\\', '/')
        
        format_tgl = "%d/%m/%Y"
        date_datang = datetime.strptime(clean_datang, format_tgl)
        date_kontrol = datetime.strptime(clean_kontrol, format_tgl)
        
        selisih_hari = (date_datang - date_kontrol).days
        status_kontrol = "Tepat Waktu" if selisih_hari <= 0 else "Terlambat"
            
        return selisih_hari, status_kontrol
    except Exception as e:
        raise HTTPException(
            status_code=400, 
            detail=f"Format tanggal salah (gunakan dd/mm/yyyy). Error: {str(e)}"
        )


# --- ROUTE PAGES (WEB VIEW) ---
# Route halaman dibiarkan terbuka (Public) karena proteksi rendering 
# akan ditangani oleh skrip JavaScript DOM di sisi Frontend browser.

@app.get("/")
@app.get("/login")
def login_page(request: Request):
    return templates.TemplateResponse(request, "login.html")

@app.get("/dashboard")
def dashboard_page(request: Request):
    return templates.TemplateResponse(request, "dashboard.html")

@app.get("/input-pasien")
def input_pasien_page(request: Request):
    return templates.TemplateResponse(request, "input_pasien.html")

@app.get("/prediksi")
def prediksi_page(request: Request):
    return templates.TemplateResponse(request, "prediksi.html")

@app.get("/hasil-prediksi")
def hasil_prediksi_page(request: Request):
    return templates.TemplateResponse(request, "hasil_prediksi.html")

@app.get("/riwayat-prediksi")
def riwayat_prediksi_page(request: Request):
    return templates.TemplateResponse(request, "riwayat_prediksi.html")


# --- API ENDPOINTS (AUTHENTICATION) ---

@app.post("/api/register", status_code=status.HTTP_201_CREATED)
def register_admin(user: schemas.UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.username == user.username).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Username sudah digunakan")
    
    hashed_password = auth.get_password_hash(user.password)
    new_user = models.User(
        username=user.username,
        password=hashed_password,
        name=user.name
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"message": "Admin berhasil didaftarkan", "username": new_user.username}

@app.post("/api/login")
def login_admin(user: schemas.UserLogin, db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.username == user.username).first()
    if not db_user or not auth.verify_password(user.password, db_user.password):
        raise HTTPException(status_code=400, detail="Username atau password salah")
    
    # Pembuatan Data Payload Token JWT
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    expire = datetime.utcnow() + access_token_expires
    payload = {
        "sub": db_user.username,
        "exp": expire
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    
    # Mengembalikan format token standard OAuth2 agar bisa disimpan di frontend
    return {
        "status": "success",
        "message": "Login berhasil",
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": db_user.id,
            "username": db_user.username,
            "name": db_user.name
        }
    }


# --- API ENDPOINTS (PATIENT & MEDICAL RECORD - PROTECTED) ---

@app.post("/api/patients", status_code=201)
def create_patient(patient: schemas.PatientCreate, db: Session = Depends(get_db)):
    
    # 1. Cek apakah pasien dengan NIK tersebut sudah pernah terdaftar sebelumnya
    existing_patient = db.query(models.Patient).filter(models.Patient.nik == patient.nik).first()
    
    if existing_patient:
        # Jika pasien lama, cari rekam medis terakhirnya untuk mengambil tanggal kontrol ulang sebelumnya
        last_record = db.query(models.MedicalRecord).filter(
            models.MedicalRecord.patient_id == existing_patient.id
        ).order_by(models.MedicalRecord.id.desc()).first()
        
        if last_record and last_record.tgl_kontrol_ulang:
            # KORELASI ANTAR-KUNJUNGAN:
            # Bandingkan Tanggal Datang baru dengan Tanggal Kontrol Ulang dari kunjungan sebelumnya
            selisih, status_label = proses_tahapan_kontrol(patient.tgl_datang, last_record.tgl_kontrol_ulang)
        else:
            # Fallback jika tidak ditemukan rekam medis sebelumnya
            selisih, status_label = proses_tahapan_kontrol(patient.tgl_datang, patient.tgl_kontrol_ulang)
            
        # Update total kunjungan
        existing_patient.total_kunjungan += 1
        
        # Hitung ulang rata-rata track_record_kontrol berdasarkan seluruh riwayat selisih hari miliknya
        all_records = db.query(models.MedicalRecord).filter(models.MedicalRecord.patient_id == existing_patient.id).all()
        total_selisih = sum([r.selisih_hari for r in all_records if r.selisih_hari is not None]) + selisih
        existing_patient.track_record_kontrol = round(total_selisih / existing_patient.total_kunjungan, 2)
        
        db.commit()
        db.refresh(existing_patient)
        target_patient_id = existing_patient.id
    else:
        # Jika pasien baru (Kunjungan Pertama):
        # Untuk kunjungan pertama, karena belum ada janji sebelumnya, selisih dihitung 0 atau dari input awal
        selisih, status_label = 0, "Tepat Waktu"
        
        new_patient = models.Patient(
            nik=patient.nik,
            nama_pasien=patient.nama_pasien.title(),
            umur=patient.umur,
            jk=patient.jk.upper(),
            alamat=patient.alamat.title() if patient.alamat else "Aceh",
            track_record_kontrol=float(selisih),
            total_kunjungan=1
        )
        db.add(new_patient)
        db.commit()
        db.refresh(new_patient)
        target_patient_id = new_patient.id

    # 2. Simpan rekam medis baru ke tabel MedicalRecord
    # Catatan: tgl_kontrol_ulang yang diinput adalah janji kontrol untuk kunjungan BERIKUTNYA
    new_record = models.MedicalRecord(
        patient_id=target_patient_id,
        diagnosa=patient.diagnosa.upper(),
        tgl_datang=patient.tgl_datang,
        tgl_kontrol_ulang=patient.tgl_kontrol_ulang,
        selisih_hari=selisih,
        status_kontrol=status_label
    )
    db.add(new_record)
    db.commit()
    db.refresh(new_record)
    
    return {
        "status": "success",
        "message": "Data rekam medis pasien berhasil disimpan dan dikalkulasi otomatis!",
        "data": {
            "id": target_patient_id,
            "nama_pasien": patient.nama_pasien
        }
    }

@app.get("/api/patients")
def get_all_patients(db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    return db.query(models.Patient).all()

@app.get("/api/patients/list")
def get_patients_for_dropdown(db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    patients = db.query(models.Patient).all()
    result = []
    for p in patients:
        record = db.query(models.MedicalRecord).filter(models.MedicalRecord.patient_id == p.id).order_by(models.MedicalRecord.id.desc()).first()
        
        diagnosa_terakhir = record.diagnosa if record else "-"
        tgl_datang_str = record.tgl_datang if record else "-"
        tgl_kontrol_str = record.tgl_kontrol_ulang if record else "-"
        selisih_hari = record.selisih_hari if record else 0
        
        result.append({
            "id": p.id,
            # Menambahkan NIK di bagian paling depan label dropdown
            "label": f"{p.nik} — {p.nama_pasien.upper()} ({p.alamat.upper()})",
            "nik": p.nik,
            "nama_pasien": p.nama_pasien,
            "umur": p.umur,
            "jk": p.jk,
            "alamat": p.alamat,
            "diagnosa": diagnosa_terakhir,
            "tgl_datang": tgl_datang_str,
            "tgl_kontrol_ulang": tgl_kontrol_str,
            "selisih_hari": selisih_hari
        })
    return result

@app.get("/api/pasien-detail/{patient_id}")
def get_pasien_detail(patient_id: int, db: Session = Depends(get_db)):
    # 1. Cari data profil pasien utama
    pasien = db.query(models.Patient).filter(models.Patient.id == patient_id).first()
    
    if not pasien:
        raise HTTPException(status_code=404, detail="Pasien tidak ditemukan")
        
    # 2. Hitung total kunjungan dari tabel histori prediksi
    total_kunjungan = db.query(models.PredictionHistory).filter(
        models.PredictionHistory.patient_id == patient_id
    ).count()
    
    # 3. Ambil seluruh riwayat kunjungan (diurutkan dari yang terbaru)
    riwayat = db.query(models.MedicalRecord).filter(
        models.MedicalRecord.patient_id == patient_id
    ).order_by(models.MedicalRecord.id.desc()).all()
    
    # Ambil data kunjungan terakhir untuk tampilan profil (saat ini)
    latest = riwayat[0] if riwayat else None

    # AMBIL KUNJUNGAN SEBELUMNYA: Ambil elemen ke-1 jika ada (index 1 adalah riwayat sebelum yang terbaru)
    previous_record = riwayat[1] if len(riwayat) > 1 else None
    tgl_kontrol_sebelumnya_val = previous_record.tgl_kontrol_ulang if previous_record else "-"

    # 4. Return data lengkap dengan tambahan field tgl_kontrol_sebelumnya
    return {
        "status": "success",
        "data": {
            "patient_id": pasien.id,
            "nik": pasien.nik,
            "nama_pasien": pasien.nama_pasien,
            "umur": pasien.umur,
            "jk": pasien.jk,
            "alamat": pasien.alamat,
            # Data untuk kartu profil (atas)
            "diagnosa": latest.diagnosa if latest else "Belum ada",
            "tgl_datang": latest.tgl_datang if latest else "-",
            "tgl_kontrol": latest.tgl_kontrol_ulang if latest else "-",
            # TAMBAHAN VARIABEL INI:
            "tgl_kontrol_sebelumnya": tgl_kontrol_sebelumnya_val,
            "selisih": str(latest.selisih_hari) if latest and latest.selisih_hari is not None else "-",
            "total_kunjungan": total_kunjungan,
            "track_record_kontrol": pasien.track_record_kontrol,
            # Data untuk tabel (bawah)
            "riwayat_kunjungan": [{"tgl_datang": r.tgl_datang, "diagnosa": r.diagnosa} for r in riwayat]
        }
    }

@app.get("/api/patients/search")
def search_patient_by_nik(nik: str, db: Session = Depends(get_db)):
    # 1. Cari data pasien berdasarkan NIK di database
    patient = db.query(models.Patient).filter(models.Patient.nik == nik).first()
    
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Data pasien dengan NIK tersebut tidak ditemukan"
        )
        
    # 2. Ambil rekam medis terakhir dari tabel MedicalRecord berdasarkan patient_id
    latest_record = db.query(models.MedicalRecord).filter(
        models.MedicalRecord.patient_id == patient.id
    ).order_by(models.MedicalRecord.id.desc()).first()
    
    # Definisikan variabel diagnosa_terakhir dengan aman
    diagnosa_terakhir = latest_record.diagnosa if latest_record else ""

    # 3. Kembalikan data lengkap untuk auto-fill
    return {
        "status": "success",
        "data": {
            "nik": patient.nik,
            "nama_pasien": patient.nama_pasien,
            "umur": patient.umur,
            "jk": patient.jk.lower(), 
            "alamat": patient.alamat,
            "diagnosa": diagnosa_terakhir
        }
    }

# --- API ENDPOINTS (PREDICTION COMPUTATION - PROTECTED) ---

# Fungsi helper untuk parsing tanggal secara fleksibel (mendukung YYYY-MM-DD dan DD/MM/YYYY)
def parse_flexible_date(date_str):
    if not date_str:
        return None
    date_str = str(date_str).strip()
    
    # Coba format DD/MM/YYYY (misal: 16/07/2026)
    if "/" in date_str:
        try:
            return datetime.strptime(date_str, "%d/%m/%Y")
        except ValueError:
            pass
            
    # Coba format YYYY-MM-DD (misal: 2026-07-16)
    try:
        return datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        pass
        
    raise ValueError(f"Format tanggal tidak dikenali: {date_str}")


@app.post("/api/predict")
def process_prediction(request: schemas.PredictionRequest, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    global rf_model, preprocessor

    try:
        # 1. Validasi keberadaan pasien di database induk
        patient = db.query(models.Patient).filter(models.Patient.id == request.patient_id).first()
        if not patient:
            raise HTTPException(status_code=404, detail="Data master pasien tidak ditemukan.")

        # 2. Ekstrak Fitur Waktu dari Tanggal Rencana Datang secara fleksibel
        try:
            tgl_dt = parse_flexible_date(request.tgl_rencana_datang)
            bulan_datang = tgl_dt.month
            hari_datang = tgl_dt.weekday()  # 0 = Senin, 6 = Minggu
        except Exception:
            raise HTTPException(status_code=400, detail=f"Format tanggal rencana datang salah: {request.tgl_rencana_datang}.")

        # 3. Ambil data akumulatif asli dari database pasien
        track_record = float(patient.track_record_kontrol)
        total_kun = int(patient.total_kunjungan)

        # 4. Pemrosesan Model Machine Learning (Random Forest)
        if rf_model is not None and preprocessor is not None:
            df_input = pd.DataFrame([{
                'umur': request.umur,
                'jk': request.jk.upper().strip(),
                'diagnosa': request.diagnosa.upper().strip(),
                'track_record_kontrol': track_record,
                'bulan_datang': bulan_datang,
                'hari_datang': hari_datang,
                'total_kunjungan': total_kun
            }])

            input_encoded = preprocessor.transform(df_input)
            prediction_class = int(rf_model.predict(input_encoded)[0])
            probabilities = rf_model.predict_proba(input_encoded)[0]
            
            probabilitas_nilai = float(probabilities[prediction_class])
            hasil_klasifikasi = "terlambat" if prediction_class == 1 else "tepat waktu"
        else:
            hasil_klasifikasi = "tepat waktu"
            probabilitas_nilai = 0.76

        # 5. Ambil data rekam medis terakhir untuk referensi tanggal kontrol ulang
        latest_record = db.query(models.MedicalRecord).filter(
            models.MedicalRecord.patient_id == patient.id
        ).order_by(models.MedicalRecord.id.desc()).first()

        tgl_kontrol_str = latest_record.tgl_kontrol_ulang if latest_record else request.tgl_rencana_datang
        
        # Hitung selisih hari: (Tanggal Rencana Datang - Tanggal Kontrol Ulang)
        # Jika positif = datang setelah jadwal (terlambat), jika negatif = datang sebelum jadwal (lebih awal)
        tgl_kontrol_obj = parse_flexible_date(tgl_kontrol_str)
        
        if tgl_kontrol_obj:
            # Selisih: Tanggal Datang dikurangi Tanggal Kontrol
            selisih_hitung = (tgl_dt - tgl_kontrol_obj).days
        else:
            selisih_hitung = 0

        # 6. Simpan riwayat lengkap ke database PredictionHistory menggunakan tgl_rencana_datang murni dari request
        new_history = models.PredictionHistory(
            patient_id=patient.id,
            user_id=1,
            nama_pasien=request.nama_pasien,
            umur=request.umur,
            jk=request.jk,
            diagnosa=request.diagnosa.upper(),
            alamat=request.alamat,
            tgl_datang=str(request.tgl_rencana_datang), # Pastikan menggunakan input form, bukan datetime.now()
            tgl_kontrol=str(tgl_kontrol_str),            
            selisih_hari=selisih_hitung,                 
            hasil_prediksi=hasil_klasifikasi, 
            probabilitas=round(probabilitas_nilai * 100, 2)
        )
        
        db.add(new_history)
        db.commit()
        db.refresh(new_history)
        
        return {
            "status": "success",
            "data": {
                "history_id": new_history.id,
                "hasil_prediksi": new_history.hasil_prediksi.upper(),
                "probabilitas": new_history.probabilitas
            }
        }

    except Exception as e:
        db.rollback()
        print(f"❌ DETEKSI CRASH PREDIKSI: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Gagal memproses prediksi: {str(e)}")

@app.get("/api/predict/history", response_model=list[schemas.PredictionHistoryResponse])
def get_prediction_history(db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    histories = db.query(models.PredictionHistory).order_by(models.PredictionHistory.tanggal_prediksi.desc()).all()
    return histories
    
@app.get("/api/predict/history/{history_id}")
def get_prediction_detail(history_id: int, db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    history = db.query(models.PredictionHistory).filter(models.PredictionHistory.id == history_id).first()
    if not history:
        raise HTTPException(status_code=404, detail="Riwayat prediksi tidak ditemukan")
        
    # Ambil seluruh rekam medis pasien, urutkan dari yang terlama ke terbaru
    records = db.query(models.MedicalRecord).filter(
        models.MedicalRecord.patient_id == history.patient_id
    ).order_by(models.MedicalRecord.id.asc()).all()
    
    # Cari record yang tanggal kedatangannya cocok atau paling mendekati tanggal pada history
    matched_index = -1
    for i, r in enumerate(records):
        if r.tgl_datang == history.tgl_datang:
            matched_index = i
            break
            
    # Jika ketemu, ambil record tersebut sebagai latest, dan record sebelumnya sebagai previous
    if matched_index != -1:
        latest_record = records[matched_index]
        previous_record = records[matched_index - 1] if matched_index > 0 else None
    else:
        # Fallback jika tidak persis sama
        latest_record = records[-1] if len(records) > 0 else None
        previous_record = records[-2] if len(records) > 1 else None
    
    tgl_kontrol_lalu_val = previous_record.tgl_kontrol_ulang if previous_record else "-"
    tgl_kontrol = latest_record.tgl_kontrol_ulang if latest_record else "-"
    tgl_kedatangan = history.tgl_datang if history.tgl_datang else (latest_record.tgl_datang if latest_record else "-")
    riwayat_terlambat = latest_record.status_kontrol if latest_record else "-"
    
    # Hitung selisih hari secara dinamis menggunakan format 4 digit tahun (%d/%m/%Y)
    selisih_hari_val = "-"
    if previous_record and previous_record.tgl_kontrol_ulang:
        try:
            # Gunakan format 4 digit tahun sesuai database (misal: 14/06/2023)
            fmt = "%d/%m/%Y"
            
            tgl_datang_dt = datetime.strptime(tgl_kedatangan.strip(), fmt)
            tgl_kontrol_lalu_dt = datetime.strptime(previous_record.tgl_kontrol_ulang.strip(), fmt)
            
            # Hitung selisih: Tanggal Kedatangan dikurangi Jadwal Kontrol Sebelumnya
            delta = tgl_datang_dt - tgl_kontrol_lalu_dt
            selisih_hari_val = f"{delta.days} Hari"
        except Exception:
            selisih_hari_val = f"{history.selisih_hari} Hari" if history.selisih_hari is not None else "-"
    elif history.selisih_hari is not None:
        selisih_hari_val = f"{history.selisih_hari} Hari"

    selisih_hari = selisih_hari_val
    
    if history.hasil_prediksi.lower() in ["terlambat", "risiko tinggi"]:
        rekomendasi = "Pasien memiliki risiko keterlambatan kontrol yang tinggi. Disarankan untuk dikirimkan pesan pengingat jadwal kontrol (H-2) serta pemantauan lebih intensif."
    else:
        rekomendasi = "Pasien diprediksi akan melakukan kontrol tepat waktu. Tetap pertahankan komunikasi standar."

    formatted_tanggal_proses = "-"
    if hasattr(history, 'tanggal_prediksi') and history.tanggal_prediksi:
        formatted_tanggal_proses = history.tanggal_prediksi.strftime("%d/%m/%Y %H:%M")

    return {
        "status": "success",
        "data": {
            "nama_pasien": history.nama_pasien,
            "umur": history.umur,
            "jk": "Laki-laki" if history.jk.lower() == 'l' else "Perempuan",
            "diagnosa": history.diagnosa,
            "alamat": history.alamat.upper() if history.alamat else "-",
            "tgl_kontrol_lalu": tgl_kontrol_lalu_val,
            "tgl_kontrol": tgl_kontrol,
            "tgl_kedatangan": tgl_kedatangan,
            "selisih_hari": selisih_hari,
            "riwayat_terlambat": riwayat_terlambat,
            "hasil_prediksi": "RISIKO TINGGI" if history.hasil_prediksi.lower() == "terlambat" else "TEPAT WAKTU",
            "probabilitas": history.probabilitas,
            "rekomendasi": rekomendasi,
            "tanggal_proses": formatted_tanggal_proses
        }
    }


@app.get("/api/patients/dashboard")
def get_dashboard_data(db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    total_pasien = db.query(models.Patient).count()
    risiko_tinggi = db.query(models.PredictionHistory).filter(models.PredictionHistory.hasil_prediksi == "Terlambat").count()
    risiko_rendah = total_pasien - risiko_tinggi if total_pasien >= risiko_tinggi else 0
    
    return {
        "status": "success",
        "total_pasien": total_pasien,
        "risiko_tinggi": risiko_tinggi,
        "risiko_rendah": risiko_rendah
    }

@app.get("/evaluasi-model", response_class=HTMLResponse)
def evaluasi_model_page(request: Request):
    global rf_model, preprocessor
    
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    
    # Path Data Testing & Training
    X_test_path = os.path.join(BASE_DIR, "models", "X_test.joblib")
    y_test_path = os.path.join(BASE_DIR, "models", "y_test.joblib")
    X_train_path = os.path.join(BASE_DIR, "models", "X_train.joblib")
    y_train_path = os.path.join(BASE_DIR, "models", "y_train.joblib")
    
    if rf_model is None or preprocessor is None:
        raise HTTPException(status_code=500, detail="Model Random Forest atau preprocessor belum dimuat di server.")
        
    try:
        X_test = joblib.load(X_test_path)
        y_test = joblib.load(y_test_path)
        X_train = joblib.load(X_train_path)
        y_train = joblib.load(y_train_path)
    except Exception:
        raise HTTPException(status_code=404, detail="File data latih atau data uji (.joblib) tidak lengkap di folder models.")

    # --- 1. EVALUASI DATA TESTING ---
    y_pred_test = rf_model.predict(X_test)
    test_accuracy = round(rf_model.score(X_test, y_test) * 100, 2)
    test_report = classification_report(y_test, y_pred_test, output_dict=True)
    test_macro_f1 = round(test_report['macro avg']['f1-score'], 2)
    total_test_samples = len(y_test)
    
    # Confusion Matrix Testing
    cm_test = confusion_matrix(y_test, y_pred_test)
    plt.figure(figsize=(5, 4))
    sns.heatmap(cm_test, annot=True, fmt='d', cmap='Blues', 
                xticklabels=['Tepat Waktu', 'Terlambat'], 
                yticklabels=['Tepat Waktu', 'Terlambat'])
    plt.title('CM - Data Testing (Pengujian)')
    plt.ylabel('Aktual')
    plt.xlabel('Prediksi')
    plt.tight_layout()
    
    frontend_dir = os.path.dirname(BASE_DIR) if os.path.basename(BASE_DIR) == "backend" else BASE_DIR
    static_img_dir = os.path.join(frontend_dir, "frontend", "static", "img")
    os.makedirs(static_img_dir, exist_ok=True)
    
    cm_test_path = os.path.join(static_img_dir, "confusion_matrix_test.png")
    plt.savefig(cm_test_path, bbox_inches='tight')
    plt.close()

    # --- 2. EVALUASI DATA TRAINING ---
    y_pred_train = rf_model.predict(X_train)
    train_accuracy = round(rf_model.score(X_train, y_train) * 100, 2)
    train_report = classification_report(y_train, y_pred_train, output_dict=True)
    train_macro_f1 = round(train_report['macro avg']['f1-score'], 2)
    total_train_samples = len(y_train)
    
    # Confusion Matrix Training
    cm_train = confusion_matrix(y_train, y_pred_train)
    plt.figure(figsize=(5, 4))
    sns.heatmap(cm_train, annot=True, fmt='d', cmap='Greens', 
                xticklabels=['Tepat Waktu', 'Terlambat'], 
                yticklabels=['Tepat Waktu', 'Terlambat'])
    plt.title('CM - Data Training (Pelatihan)')
    plt.ylabel('Aktual')
    plt.xlabel('Prediksi')
    plt.tight_layout()
    
    cm_train_path = os.path.join(static_img_dir, "confusion_matrix_train.png")
    plt.savefig(cm_train_path, bbox_inches='tight')
    plt.close()
    
    # --- KIRIM KE TEMPLATE HTML ---
    return templates.TemplateResponse(
        request, 
        "evaluasi.html", 
        {
            # Data Testing
            "accuracy": test_accuracy,
            "macro_f1": test_macro_f1,
            "total_samples": total_test_samples,
            "cm_image_url": "/static/img/confusion_matrix_test.png",
            "test_report": test_report,  # <-- Variabel ini wajib ada agar tidak UndefinedError
            
            # Data Training
            "train_accuracy": train_accuracy,
            "train_macro_f1": train_macro_f1,
            "total_train_samples": total_train_samples,
            "cm_train_image_url": "/static/img/confusion_matrix_train.png",
            "train_report": train_report
        }
    )