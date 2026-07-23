import pandas as pd
from datetime import datetime
from database import SessionLocal, engine  # Sesuaikan path import dengan struktur projectmu
import models

def import_data():
    # 1. Inisialisasi Session Database
    db = SessionLocal()
    print("=== MEMULAI PROSES MIGRATION & IMPORT DATA MASTER ===")

    try:
        # 2. Baca file CSV hasil cleaning dari Colab
        csv_file = 'data_pasien_final_bersih.csv'
        df = pd.read_csv(csv_file)
        
        # Urutkan berdasarkan nama dan tanggal datang secara kronologis (dari paling lama ke terbaru)
        df = df.sort_values(by=['nama_pasien', 'tgl_datang']).reset_index(drop=True)

        # 3. Pengelompokan Data untuk Tabel Induk 'patients'
        # Kita ambil kondisi akumulatif terakhir (baris paling baru) dari setiap pasien
        pasien_unique = df.groupby('nama_pasien').last().reset_index()
        
        print(f"Mengimport {len(pasien_unique)} data induk pasien ke tabel 'patients'...")
        
        pasien_mapping = {} # Untuk menyimpan hubungan antara nama_pasien dan id dari SQLite
        
        for index, row in pasien_unique.iterrows():
            # Generate NIK dummy 16 digit berbasis indeks agar unik
            nik_dummy = f"110101{1000000000 + index}"
            
            # Hitung total kunjungan riwayat asli pasien tersebut dari dataset
            total_kun = int(df[df['nama_pasien'] == row['nama_pasien']].shape[0])
            
            # Buat objek model Patient baru
            new_patient = models.Patient(
                nik=nik_dummy,
                nama_pasien=row['nama_pasien'].title(), # Format huruf kapital di awal kata
                umur=int(row['umur']),
                jk=row['jk'].upper(),
                alamat=row['alamat'].title() if pd.notna(row['alamat']) else "Aceh",
                track_record_kontrol=float(row['track_record_kontrol']),
                total_kunjungan=total_kun
            )
            db.add(new_patient)
            db.flush()  # Mengambil ID auto-increment yang baru digenerate oleh SQLite
            
            # Simpan ID pasien ke dictionary mapping
            pasien_mapping[row['nama_pasien'].lower()] = new_patient.id

        print("[SUKSES] Tabel 'patients' berhasil terisi.")

        # 4. Import Seluruh Riwayat Transaksional ke Tabel 'medical_records'
        print(f"\nMengimport {len(df)} baris riwayat kunjungan ke tabel 'medical_records'...")
        
        for index, row in df.iterrows():
            patient_id = pasien_mapping.get(row['nama_pasien'].lower())
            
            if patient_id:
                # Konversi format tanggal dari CSV (YYYY-MM-DD) ke format string UI kamu (dd/mm/yyyy)
                tgl_datang_dt = datetime.strptime(row['tgl_datang'], "%Y-%m-%d")
                tgl_kontrol_dt = datetime.strptime(row['tgl_kontrol_ulang'], "%Y-%m-%d")
                
                tgl_datang_str = tgl_datang_dt.strftime("%d/%m/%Y")
                tgl_kontrol_str = tgl_kontrol_dt.strftime("%d/%m/%Y")
                
                status_txt = "Terlambat" if row['label'] == 1 else "Tepat Waktu"
                
                new_record = models.MedicalRecord(
                    patient_id=patient_id,
                    diagnosa=row['diagnosa'].upper(),
                    tgl_datang=tgl_datang_str,
                    tgl_kontrol_ulang=tgl_kontrol_str,
                    selisih_hari=int(row['selisih_hari']),
                    status_kontrol=status_txt
                )
                db.add(new_record)

        # Commit seluruh transaksi data jika tidak ada error
        db.commit()
        print("[SUKSES] Tabel 'medical_records' berhasil terisi dengan riwayat sinkron.")
        print("\n=== DATA MASTER BERHASIL DIMIGRASI 100% CORRECTION ===")

    except Exception as e:
        db.rollback()
        print(f"\n[ERROR] Proses import gagal, database di-rollback. Detail: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    import_data()