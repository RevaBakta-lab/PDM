# Agenda Publikasi & Dokumentasi

Aplikasi manajemen agenda publikasi, konten media sosial, liputan dokumentasi, dan pembagian tim menggunakan **Python 3** + **SQLite**.

## Menjalankan Secara Lokal / Satu Wi-Fi (LAN)

```bash
python server.py
```

- Akses di komputer sendiri: `http://127.0.0.1:8000`
- Akses dari HP/perangkat lain di Wi-Fi yang sama: `http://<IP-LOKAL-KOMPUTER>:8000`

## Deploy ke Cloud (Online 24 Jam)

Proyek ini sudah dilengkapi `render.yaml`, `Procfile`, dan `Dockerfile`:

1. **Render (Blueprint / 1-Klik via GitHub)**
   - Push folder ini ke repository GitHub Anda.
   - Buka Render Dashboard → **New** → **Blueprint** → pilih repository Anda.
   - Render otomatis membaca `render.yaml`, menjalankan `python server.py`, dan menyimpan `agenda.db` di *persistent disk* `/var/data`.

2. **Railway / Docker / VPS**
   - Railway mendeteksi `Procfile` atau `Dockerfile` secara otomatis.
   - Atur environment variable `DATABASE_PATH` ke lokasi volume persisten (misalnya `/data/agenda.db`).
