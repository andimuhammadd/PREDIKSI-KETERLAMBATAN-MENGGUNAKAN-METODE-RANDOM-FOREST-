const BASE_URL = "http://127.0.0.1:8000/api";

// Helper HTTP Request yang otomatis menyisipkan Token JWT secara global
async function fetchAPI(endpoint, options = {}) {
    const url = `${BASE_URL}${endpoint}`;
    
    // Ambil token JWT yang tersimpan di LocalStorage
    const token = localStorage.getItem("user_token");

    const defaultHeaders = {
        'Content-Type': 'application/json',
    };

    // Jika token tersedia, masukkan secara otomatis ke dalam Authorization Header
    if (token) {
        defaultHeaders['Authorization'] = `Bearer ${token}`;
    }

    options.headers = { ...defaultHeaders, ...options.headers };

    try {
        const response = await fetch(url, options);
        
        // Tangani jika token kedaluwarsa / tidak valid di tengah jalan (401)
        if (response.status === 401) {
            localStorage.clear();
            window.location.href = "/login";
            throw new Error("Sesi telah berakhir. Silakan login kembali.");
        }

        const responseData = await response.json();

        if (!response.ok) {
            throw new Error(responseData.detail || 'Terjadi kesalahan pada server.');
        }

        return { success: true, data: responseData };
    } catch (error) {
        console.error(`API Error (${endpoint}):`, error.message);
        return { success: false, error: error.message };
    }
}

// =========================================================================
// 1. FUNGSI AUTENTIKASI ADMIN
// =========================================================================
async function loginAdmin(username, password) {
    try {
        const response = await fetch(`${BASE_URL}/login`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ username, password })
        });
        
        const data = await response.json();
        
        if (response.ok && data.status === "success") {
            // 🌟 AMANKAN DUA-DUANYA AGAR TIDAK BENTROK:
            localStorage.setItem("user_token", data.access_token);  // Untuk fetchAPI data pasien
            localStorage.setItem("admin_session", data.access_token); // Untuk lolos checkSession bawaan
            
            if (data.user) {
                localStorage.setItem("user_name", data.user.name || data.user.username);
            }
            
            return { 
                success: true, 
                access_token: data.access_token, 
                user: data.user 
            };
        } else {
            return { 
                success: false, 
                error: data.detail || "Username atau password salah." 
            };
        }
    } catch (err) {
        console.error("Eror API Login:", err);
        return { 
            success: false, 
            error: "Tidak dapat terhubung ke server backend." 
        };
    }
}

function logoutAdmin() {
    localStorage.removeItem('user_token');
    localStorage.removeItem('admin_session');
    localStorage.removeItem('user_name');
    window.location.href = 'login';
}

function checkSession() {
    // Cek salah satu yang valid
    const session = localStorage.getItem('admin_session') || localStorage.getItem('user_token');
    if (!session && !window.location.pathname.includes('login')) {
        window.location.href = 'login';
    }
}

// =========================================================================
// 2. FUNGSI KELOLA DATA PASIEN (Sekarang otomatis membawa Token JWT)
// =========================================================================
async function tambahPasien(patientData) {
    return await fetchAPI('/patients', {
        method: 'POST',
        body: JSON.stringify(patientData)
    });
}

async function getDaftarPasien() {
    const result = await fetchAPI('/patients', { method: 'GET' });
    return result.success ? result.data : [];
}

// =========================================================================
// 3. FUNGSI PREDIKSI & RIWAYAT
// =========================================================================
async function prosesPrediksiPasien(predictionData) {
    return await fetchAPI('/predict', {
        method: 'POST',
        body: JSON.stringify(predictionData)
    });
}

async function getRiwayatPrediksi() {
    const result = await fetchAPI('/predictions', { method: 'GET' });
    return result.success ? result.data : [];
}

// Handler DOM (Tetap pertahankan logika dropdown halaman prediksi kamu)
document.addEventListener("DOMContentLoaded", function () {
    const patientSelect = document.getElementById("patient_select"); 
    if (patientSelect) {
        let patientDataStore = {}; 

        fetch("http://127.0.0.1:8000/api/patients/list")
            .then(res => res.json())
            .then(data => {
                patientSelect.innerHTML = '<option value="">-- Pilih Pasien --</option>';
                data.forEach(p => {
                    patientDataStore[p.id] = p; 
                    let opt = document.createElement("option");
                    opt.value = p.id;
                    opt.textContent = p.label;
                    patientSelect.appendChild(opt);
                });
            })
            .catch(err => console.error("Gagal memuat daftar pasien:", err));

        patientSelect.addEventListener("change", function () {
            const selectedId = this.value;
            if (selectedId && patientDataStore[selectedId]) {
                const p = patientDataStore[selectedId];
                document.getElementById("ui_nama").textContent = p.nama_pasien;
                document.getElementById("ui_umur").textContent = p.umur;
                document.getElementById("ui_jk").textContent = p.jk === 'l' ? 'Laki-laki' : 'Perempuan';
                document.getElementById("ui_diagnosa").textContent = p.diagnosa;
                document.getElementById("ui_alamat").textContent = p.alamat;
            }
        });
    }
});