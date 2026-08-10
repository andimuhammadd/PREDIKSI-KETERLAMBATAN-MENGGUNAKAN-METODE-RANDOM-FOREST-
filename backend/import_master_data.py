import pandas as pd
from datetime import datetime
from database import SessionLocal, engine
import models

def import_data():
    db = SessionLocal()
    print("=== MEMULAI PROSES MIGRATION & IMPORT DATA EXCEL KE SQLITE ===")

    try:
        # 1. Baca file Excel (pastikan 'data_pasien.xlsx' berada di folder backend yang sama)
        excel_file = 'data_pasien.xlsx'
        df = pd.read_excel(excel_file)
        
        # Bersihkan nama kolom dari spasi tersembunyi jika ada
        df.columns = df.columns.str.strip()

        # Konversi kolom tanggal Excel ke format datetime untuk diurutkan
        df['tgl_datang_dt'] = pd.to_datetime(df['tgl_datang'], format='%d/%m/%Y', errors='coerce')
        df['tgl_kontrol_dt'] = pd.to_datetime(df['tgl_kontrol_ulang'], format='%d/%m/%Y', errors='coerce')

        # Urutkan secara kronologis berdasarkan nama pasien dan tanggal datang
        df = df.sort_values(by=['nama_pasien', 'tgl_datang_dt']).reset_index(drop=True)

        # 2. Kelompokkan data untuk tabel induk 'patients' (ambil baris terakhir per pasien)
        pasien_unique = df.groupby('nama_pasien').last().reset_index()
        
        print(f"Mengimport {len(pasien_unique)} data induk pasien ke tabel 'patients'...")
        pasien_mapping = {} 
        
        for index, row in pasien_unique.iterrows():
            nik_dummy = f"110101{1000000000 + index}"
            total_kun = int(df[df['nama_pasien'] == row['nama_pasien']].shape[0])
            
            new_patient = models.Patient(
                nik=nik_dummy,
                nama_pasien=str(row['nama_pasien']).title(),
                umur=int(row['umur']),
                jk=str(row['jk']).upper(),
                alamat=str(row['alamat']).title() if pd.notna(row['alamat']) else "Aceh",
                track_record_kontrol=1.0, # Nilai default awal
                total_kunjungan=total_kun
            )
            db.add(new_patient)
            db.flush() # Mengambil ID auto-increment dari SQLite
            
            pasien_mapping[str(row['nama_pasien']).strip().lower()] = new_patient.id

        print("[SUKSES] Tabel 'patients' berhasil terisi.")

        # 3. Import Seluruh Riwayat ke Tabel 'medical_records' dengan Perhitungan Kronologis
        print(f"\nMengimport {len(df)} baris riwayat kunjungan ke tabel 'medical_records'...")
        
        # Kelompokkan baris berdasarkan pasien agar bisa melacak kunjungan sebelumnya
        for patient_name, group in df.groupby('nama_pasien'):
            patient_id = pasien_mapping.get(str(patient_name).strip().lower())
            if not patient_id:
                continue
                
            prev_kontrol_dt = None
            
            for index, row in group.iterrows():
                tgl_datang_dt = row['tgl_datang_dt']
                tgl_kontrol_dt = row['tgl_kontrol_dt']
                
                # Pastikan format string tanggal aman disimpan ke SQLite (bukan objek Timestamp Pandas)
                if pd.notna(tgl_datang_dt):
                    tgl_datang_str = tgl_datang_dt.strftime("%d/%m/%Y")
                else:
                    tgl_datang_str = str(row['tgl_datang'])
                    
                if pd.notna(tgl_kontrol_dt):
                    tgl_kontrol_str = tgl_kontrol_dt.strftime("%d/%m/%Y")
                else:
                    tgl_kontrol_str = str(row['tgl_kontrol_ulang'])
                
                # Hitung selisih hari: Tanggal Datang Sekarang dikurangi Jadwal Kontrol Sebelumnya
                if prev_kontrol_dt is not None and pd.notna(tgl_datang_dt):
                    delta = tgl_datang_dt - prev_kontrol_dt
                    selisih = delta.days
                else:
                    # Kunjungan pertama pasien
                    selisih = 0
                
                # Tentukan status kontrol: Terlambat jika selisih lebih dari 3 hari
                if selisih > 3:
                    status_k = "Terlambat"
                else:
                    status_k = "Tepat Waktu"
                
                new_record = models.MedicalRecord(
                    patient_id=patient_id,
                    diagnosa=str(row['diagnosa']).upper(),
                    tgl_datang=tgl_datang_str,
                    tgl_kontrol_ulang=tgl_kontrol_str,
                    selisih_hari=int(selisih),
                    status_kontrol=status_k
                )
                db.add(new_record)
                
                # Simpan tanggal kontrol ini untuk dipakai sebagai acuan kunjungan berikutnya
                prev_kontrol_dt = tgl_kontrol_dt

        db.commit()
        print("[SUKSES] Seluruh data Excel berhasil dimigrasi ke SQLite dengan perhitungan selisih dan aturan > 3 hari!")

    except Exception as e:
        db.rollback()
        print(f"\n[ERROR] Gagal import data: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    import_data()