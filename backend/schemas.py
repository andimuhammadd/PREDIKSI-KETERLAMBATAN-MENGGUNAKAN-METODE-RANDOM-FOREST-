from pydantic import BaseModel
from typing import Optional
from datetime import datetime

# =========================================================================
# 1. SKEMA AUTENTIKASI ADMIN
# =========================================================================
class UserLogin(BaseModel):
    username: str
    password: str

class UserCreate(BaseModel):
    username: str
    password: str
    name: str

# =========================================================================
# 2. SKEMA DATA PASIEN (Mewajibkan input NIK dari Frontend)
# =========================================================================
class PatientCreate(BaseModel):
    nik: str = "110101XXXXXXXXXX" # Tambahan kolom NIK wajib 16 digit
    nama_pasien: str         
    umur: int                
    jk: str                  
    diagnosa: str            
    tgl_datang: str          
    tgl_kontrol_ulang: str    
    alamat: Optional[str] = None

# =========================================================================
# 3. SKEMA RESPON DATA PASIEN (Menampilkan Fitur Baru di Web)
# =========================================================================
class PatientResponse(BaseModel):
    id: int
    nik: Optional[str]
    nama_pasien: str
    umur: int
    jk: str
    diagnosa: str
    tgl_datang: str
    tgl_kontrol_ulang: str
    selisih_hari: int        
    status_kontrol: str      
    track_record_kontrol: float # Tampilkan rapor historisnya di UI
    total_kunjungan: int        # Tampilkan total kunjungan di UI

    class Config:
        from_attributes = True

# =========================================================================
# 4. SKEMA PREDIKSI MACHINE LEARNING (Sinkron Model 76.19%)
# =========================================================================
class PredictionRequest(BaseModel):
    patient_id: int
    nama_pasien: str
    umur: int
    jk: str
    alamat: str
    diagnosa: str
    track_record_kontrol: float # Menggantikan kunjungan_sebelumnya bawaan lama
    total_kunjungan: int        # Fitur baru penunjang akurasi
    tgl_rencana_datang: str     # Dipakai backend untuk ekstrak bulan dan hari datang

    class Config:
        from_attributes = True

class PredictionHistoryResponse(BaseModel):
    id: int
    user_id: Optional[int] = None
    patient_id: Optional[int] = None  
    nama_pasien: str
    umur: int
    jk: str
    diagnosa: str
    alamat: str
    hasil_prediksi: str
    probabilitas: float
    tanggal_prediksi: datetime  

    class Config:
        from_attributes = True