from sqlalchemy import Column, Integer, String, Date, ForeignKey, Float, DateTime
from sqlalchemy.sql import func
from database import Base
from sqlalchemy.orm import relationship

# 1. Tabel Users (Admin)
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    username = Column(String, unique=True, index=True, nullable=False)
    password = Column(String, nullable=False)
    name = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# 2. Tabel Pasien (Data Master Induk)
class Patient(Base):
    __tablename__ = "patients"
    
    id = Column(Integer, primary_key=True, index=True)
    nik = Column(String(16), unique=True, index=True, nullable=True) # Tambahan kolom NIK unik
    nama_pasien = Column(String, nullable=False)
    umur = Column(Integer, nullable=False)
    jk = Column(String, nullable=False)
    alamat = Column(String, nullable=False)
    
    # Fitur Baru untuk suplai ke Model Random Forest
    track_record_kontrol = Column(Float, default=0.0, nullable=False) # Tambahan fitur baru
    total_kunjungan = Column(Integer, default=0, nullable=False)      # Tambahan fitur baru
    
    prediction_histories = relationship("PredictionHistory", back_populates="patient")

# 3. Tabel Rekam Medis / Kontrol Ulang (Data Transaksional Historis)
class MedicalRecord(Base):
    __tablename__ = "medical_records"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    patient_id = Column(Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    diagnosa = Column(String, nullable=False)     
    tgl_datang = Column(String, nullable=False)   
    tgl_kontrol_ulang = Column(String, nullable=False) 
    selisih_hari = Column(Integer, nullable=True) 
    status_kontrol = Column(String, nullable=True) 

# 4. Tabel Riwayat Hasil Prediksi (Untuk Halaman Riwayat Prediksi)
class PredictionHistory(Base):
    __tablename__ = "prediction_histories"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=True) 
    
    nama_pasien = Column(String, nullable=False)
    umur = Column(Integer, nullable=False)
    jk = Column(String, nullable=False)
    diagnosa = Column(String, nullable=False)
    alamat = Column(String, nullable=False)
    
    # Tambahan Kolom Tanggal & Selisih untuk Menyinkronkan Halaman Hasil Prediksi
    tgl_datang = Column(String, nullable=True)
    tgl_kontrol = Column(String, nullable=True)
    selisih_hari = Column(Integer, nullable=True)
    
    hasil_prediksi = Column(String, nullable=False)
    probabilitas = Column(Float, nullable=False)
    tanggal_prediksi = Column(DateTime(timezone=True), server_default=func.now())

    patient = relationship("Patient", back_populates="prediction_histories")