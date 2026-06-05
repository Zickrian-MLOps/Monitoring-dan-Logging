# 📊 Monitoring & Logging — ML Model Inference

Dokumentasi end-to-end cara menjalankan monitoring model ML inference menggunakan **Prometheus Exporter**, **Docker Model Serving**, **Prometheus**, **Grafana**, dan **Alerting via Brevo (email)**.

---

## 📋 Arsitektur Sistem

```
┌─────────────┐     ┌────────────────────┐     ┌────────────┐     ┌─────────┐
│ inference.py │────▶│ prometheus_exporter │────▶│ Prometheus │────▶│ Grafana │
│  (client)    │     │   (port 8001)      │     │ (port 9090)│     │ (3000)  │
└─────────────┘     └────────┬───────────┘     └────────────┘     └────┬────┘
                             │                                          │
                             ▼                                          ▼
                    ┌─────────────────┐                        ┌──────────────┐
                    │ Docker ML Model │                        │ Brevo (SMTP) │
                    │   (port 8000)   │                        │  Email Alert │
                    └─────────────────┘                        └──────────────┘
```

---

## 🚀 Langkah-langkah End-to-End

### Step 1: Pull Docker Image Model

Pull image model ML yang sudah di-build sebelumnya:

```bash
docker pull <nama-image-model>
```

> Ganti `<nama-image-model>` dengan nama image Docker model kamu, contoh:  
> `docker pull ghcr.io/username/diabetes-model:latest`

---

### Step 2: Jalankan Docker Model Serving

Jalankan container model di port **8000**:

```bash
docker run -d --name ml-model -p 8000:8080 <nama-image-model>
```

Verifikasi model sudah jalan:

```bash
curl http://localhost:8000/invocations
```

---

### Step 3: Jalankan Prometheus Exporter

Exporter ini berfungsi sebagai **proxy + metrics collector**. Dia menerima request inference, meneruskan ke model, dan mencatat metrik.

#### Install dependencies:

```bash
pip install flask prometheus_client requests psutil
```

#### Jalankan exporter:

```bash
python prometheus_exporter.py
```

Output:
```
Exporter running on http://localhost:8001 | proxy to MODEL_URL=http://localhost:8000/invocations
```

#### Verifikasi metrik sudah tersedia:

```bash
curl http://localhost:8001/metrics
```

---

### Step 4: Jalankan Prometheus (Docker)

Pastikan file `prometheus.yml` sudah ada:

```yaml
global:
  scrape_interval: 5s

scrape_configs:
  - job_name: "msml_exporter"
    metrics_path: /metrics
    static_configs:
      - targets: ["host.docker.internal:8001"]
```

Jalankan Prometheus di Docker:

```bash
docker run -d \
  --name prometheus \
  -p 9090:9090 \
  --add-host=host.docker.internal:host-gateway \
  -v $(pwd)/prometheus.yml:/etc/prometheus/prometheus.yml \
  prom/prometheus
```

#### Verifikasi Prometheus:

1. Buka browser: **http://localhost:9090**
2. Masuk ke menu **Status → Targets**
3. Pastikan target `msml_exporter` statusnya **UP** (hijau)

---

### Step 5: Jalankan Grafana (Docker) dengan SMTP Brevo

Jalankan Grafana dengan konfigurasi SMTP Brevo agar bisa kirim email alerting:

```bash
docker run -d \
  --name grafana \
  -p 3000:3000 \
  --add-host=host.docker.internal:host-gateway \
  -e GF_SMTP_ENABLED=true \
  -e GF_SMTP_HOST=smtp-relay.brevo.com:587 \
  -e GF_SMTP_USER=<email-brevo-kamu> \
  -e GF_SMTP_PASSWORD=<smtp-key-brevo-kamu> \
  -e GF_SMTP_FROM_ADDRESS=<email-pengirim> \
  -e GF_SMTP_FROM_NAME="Grafana Alert" \
  grafana/grafana
```

> ⚠️ **Ganti** `<email-brevo-kamu>`, `<smtp-key-brevo-kamu>`, dan `<email-pengirim>` dengan kredensial Brevo kamu.
>
> SMTP Key bisa didapat dari: **Brevo Dashboard → Settings → SMTP & API → SMTP Keys**

#### Login Grafana:

- URL: **http://localhost:3000**
- Username: `admin`
- Password: `admin` (akan diminta ganti saat pertama login)

---

### Step 6: Generate Traffic (Inference Requests)

Jalankan script inference untuk menghasilkan data metrik:

```bash
python inference.py
```

Script ini akan mengirim **40 request** dengan interval 1 detik ke exporter, yang kemudian diteruskan ke model.

---

## 📈 Setup Grafana — Data Source & Dashboard

### 6.1 Tambah Data Source Prometheus

1. Buka Grafana → **⚙️ Connections** (sidebar kiri) → **Data Sources**
2. Klik **"Add data source"**
3. Pilih **Prometheus**
4. Isi konfigurasi:
   - **URL**: `http://host.docker.internal:9090`
5. Klik **"Save & Test"** — pastikan muncul ✅ "Successfully queried the Prometheus API"

---

### 6.2 Buat Dashboard Monitoring

1. Klik **"+"** → **Dashboard** → **"Add visualization"**
2. Pilih data source: **Prometheus**
3. Buat panel untuk masing-masing metrik berikut:

#### Metrik yang Tersedia:

| No | Metrik | Tipe | Deskripsi |
|----|--------|------|-----------|
| 1 | `inference_requests_total` | Counter | Total request inference masuk |
| 2 | `inference_success_total` | Counter | Total request berhasil |
| 3 | `inference_failed_total` | Counter | Total request gagal |
| 4 | `inference_latency_seconds_sum` | Histogram | Total waktu latency |
| 5 | `inference_latency_seconds_count` | Histogram | Jumlah observasi latency |
| 6 | `inference_inprogress` | Gauge | Request yang sedang diproses |
| 7 | `system_cpu_usage_percent` | Gauge | Penggunaan CPU (%) |
| 8 | `system_memory_usage_percent` | Gauge | Penggunaan Memory (%) |

#### Contoh Query PromQL di Grafana:

| Panel | Query PromQL |
|-------|-------------|
| Request Rate (per menit) | `rate(inference_requests_total[1m])` |
| Average Latency | `rate(inference_latency_seconds_sum[1m]) / rate(inference_latency_seconds_count[1m])` |
| CPU Usage | `system_cpu_usage_percent` |
| Memory Usage | `system_memory_usage_percent` |
| Inference In-Progress | `inference_inprogress` |
| Success Total | `inference_success_total` |
| Failed Total | `inference_failed_total` |

#### Cara buat panel:

1. Klik **"Add visualization"**
2. Pilih data source **Prometheus**
3. Masukkan query PromQL di kolom **"Metrics browser"**
4. Atur visualisasi (Time series, Gauge, Stat, dll)
5. Klik **Apply**
6. Ulangi untuk setiap metrik
7. Klik 💾 **Save dashboard** → beri nama, misal: "ML Inference Monitoring"

---

## 🚨 Setup Alerting (Grafana + Brevo Email)

### 7.1 Setup Contact Point (Email via Brevo)

1. Buka **Alerting** (🔔 ikon lonceng) → **Contact points**
2. Klik **"+ Add contact point"**
3. Isi:
   - **Name**: `Email Brevo`
   - **Integration**: pilih **Email**
   - **Addresses**: masukkan email tujuan notifikasi (email penerima alert)
4. Klik **"Test"** untuk verifikasi email terkirim
5. Klik **"Save contact point"**

---

### 7.2 Buat Alert Rules

1. Buka **Alerting** → **Alert rules**
2. Klik **"+ New alert rule"**

#### Contoh Alert Rule 1: High CPU Usage

| Field | Value |
|-------|-------|
| Rule name | High CPU Usage |
| Query (A) | `system_cpu_usage_percent` |
| Condition | IS ABOVE `80` |
| Evaluate every | `1m` |
| For | `2m` |
| Contact point | `Email Brevo` |

#### Contoh Alert Rule 2: High Memory Usage

| Field | Value |
|-------|-------|
| Rule name | High Memory Usage |
| Query (A) | `system_memory_usage_percent` |
| Condition | IS ABOVE `85` |
| Evaluate every | `1m` |
| For | `2m` |
| Contact point | `Email Brevo` |

#### Contoh Alert Rule 3: High Inference Request Rate

| Field | Value |
|-------|-------|
| Rule name | High Inference Request Rate |
| Query (A) | `rate(inference_requests_total[1m])` |
| Condition | IS ABOVE `10` |
| Evaluate every | `1m` |
| For | `1m` |
| Contact point | `Email Brevo` |

#### Cara lengkap buat alert:

1. Klik **"+ New alert rule"**
2. **Section 1 — Define query and alert condition:**
   - Pilih data source: Prometheus
   - Masukkan query PromQL
   - Set threshold di bagian **Expressions** → Reduce → Threshold
3. **Section 2 — Set evaluation behavior:**
   - Buat/pilih folder dan evaluation group
   - Set **"Evaluate every"** dan **"For"**
4. **Section 3 — Add annotations:**
   - Summary: misal `CPU usage above 80%`
5. **Section 4 — Configure notifications:**
   - Pilih contact point: `Email Brevo`
6. Klik **"Save rule and exit"**

---

## ✅ Verifikasi End-to-End

| Step | Cek | Expected |
|------|-----|----------|
| 1 | `docker ps` | Container model & prometheus & grafana running |
| 2 | `curl localhost:8001/metrics` | Metrik Prometheus tampil |
| 3 | Prometheus Targets | Status UP |
| 4 | Grafana Dashboard | Grafik metrik muncul |
| 5 | Trigger alert (jalankan `inference.py` berulang) | Email masuk dari Brevo |

---

## 📁 Struktur File

```
Monitoring dan Logging/
├── prometheus_exporter.py    # Exporter + proxy ke model
├── prometheus.yml            # Config scrape Prometheus
├── inference.py              # Script untuk generate traffic
├── bukti monitoring Prometheus/   # Screenshot monitoring di Prometheus
├── bukti monitoring Grafana/      # Screenshot dashboard Grafana
├── bukti alerting Grafana/        # Screenshot alert rules & notifikasi
└── README.md                 # Dokumentasi ini
```

---

## 🔧 Troubleshooting

| Masalah | Solusi |
|---------|--------|
| Target Prometheus DOWN | Pastikan exporter sudah jalan di port 8001 dan `--add-host` sudah ditambahkan |
| Grafana tidak bisa konek Prometheus | Coba URL `http://host.docker.internal:9090` atau IP host |
| Email alert tidak terkirim | Cek SMTP key Brevo masih aktif, cek spam folder |
| Model error 400/500 | Pastikan format payload sesuai (lihat `inference.py`) |
| `host.docker.internal` tidak resolve | Tambah `--add-host=host.docker.internal:host-gateway` saat docker run |

---

## 📝 Catatan

- Prometheus scrape interval di-set **5 detik** agar metrik cepat ter-update.
- Exporter berjalan di **port 8001**, model di **port 8000**.
- Brevo SMTP harus diaktifkan **sebelum** menjalankan Grafana (lewat environment variable).
- Alert akan dalam status **Pending** dulu selama durasi **"For"** sebelum berubah ke **Firing** dan mengirim email.
