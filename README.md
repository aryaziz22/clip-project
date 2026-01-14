# 🎬 AI Auto-Clipper - YouTube Shorts Generator

Aplikasi otomatis untuk menganalisis video YouTube dan membuat YouTube Shorts/TikTok clips berkualitas tinggi menggunakan AI (Groq API).

## ✨ Fitur

- 🤖 **AI-Powered Analysis**: Menggunakan Groq LLM (llama-3.3-70b-versatile) untuk analisis transkrip
- 📹 **Smart Cropping**: Deteksi wajah pembicara otomatis dengan MediaPipe + YOLO
- 🎯 **Dynamic Clip Selection**: Jumlah klip dinamis berdasarkan kualitas momen
- 📊 **Sentence Boundary Aware**: Memastikan klip tidak memotong di tengah kalimat
- 🚀 **Fast Processing**: Menggunakan yt-dlp, FFmpeg, dan Groq API
- 💾 **Automatic Cleanup**: Source video otomatis dihapus setelah processing
- 🎨 **Thumbnail Generation**: Membuat thumbnail dengan crop yang konsisten

## 📋 Prerequisites

- Python 3.9+
- FFmpeg (https://ffmpeg.org/download.html)
- yt-dlp (akan diinstall via pip)
- Groq API Key (gratis dari https://console.groq.com/keys)

### Install FFmpeg

**Windows:**
```bash
# Menggunakan Chocolatey
choco install ffmpeg

# Atau download manual dari https://ffmpeg.org/download.html
# Dan tambahkan ke PATH
```

**macOS:**
```bash
brew install ffmpeg
```

**Linux:**
```bash
sudo apt-get install ffmpeg
```

## 🚀 Quick Start

### 1. Clone Repository
```bash
git clone <repository-url>
cd "TIF 22/Project Clipper"
```

### 2. Setup Python Virtual Environment
```bash
python -m venv venv

# Activate venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure API Key

**Option A: Menggunakan .env file (Recommended)**

1. Copy `.env.example` ke `.env`:
```bash
cp .env.example .env
```

2. Edit `.env` dan masukkan Groq API key:
```
GROQ_API_KEY=***REMOVED***
GROQ_MODEL=llama-3.3-70b-versatile
```

**Option B: Mendapatkan Groq API Key**

1. Buka https://console.groq.com/keys
2. Sign up dengan Google/Email (gratis)
3. Verify email Anda
4. Copy API key yang diberikan
5. Paste ke `.env` file

### 5. Run Application

```bash
# Menggunakan virtual environment
python app.py

# Atau dengan path lengkap
venv\Scripts\python.exe app.py
```

Aplikasi akan berjalan di: **http://localhost:5000**

## 📖 Cara Penggunaan

### Via Web Interface

1. Buka http://localhost:5000 di browser
2. Paste YouTube video URL (format: https://youtu.be/xxx atau https://www.youtube.com/watch?v=xxx)
3. Klik "Analyze"
4. Tunggu hasil analisis (menganalisis transkrip video)
5. Review hasil clip yang terdeteksi
6. Klik "Download Clips" untuk download hasil processing
7. Clips akan tersimpan di folder `static/clips/`

### Format URL yang Didukung

- ✅ `https://youtu.be/dQw4w9WgXcQ`
- ✅ `https://www.youtube.com/watch?v=dQw4w9WgXcQ`
- ✅ `https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10s`
- ✅ `https://www.youtube.com/watch?v=dQw4w9WgXcQ&si=xxxxx`

## ⚙️ Configuration

Edit `.env` file untuk customize:

```bash
# Groq API Key (REQUIRED)
GROQ_API_KEY=***REMOVED***

# Model Groq (optional, default: llama-3.3-70b-versatile)
GROQ_MODEL=llama-3.3-70b-versatile

# Path ke yt-dlp (optional, auto-detect jika di PATH)
# YTDLP_BIN=/path/to/yt-dlp

# Path ke ffmpeg (optional, auto-detect jika di PATH)
# FFMPEG_BIN=/path/to/ffmpeg

# Flask debug mode
FLASK_DEBUG=True
FLASK_ENV=development
```

### Available Groq Models

- `llama-3.3-70b-versatile` (Recommended - paling powerful)
- `llama-3.1-8b-instant` (Faster, untuk testing)
- `mixtral-8x7b-32768` (Alternative)

## 📁 Project Structure

```
Project Clipper/
├── app.py                 # Main Flask application
├── requirements.txt       # Python dependencies
├── .env                   # Environment variables (⚠️ DO NOT COMMIT)
├── .env.example          # Template untuk .env
├── .gitignore            # Git ignore rules
├── README.md             # Dokumentasi ini
├── yolov8n.pt           # YOLO model untuk face detection
│
├── templates/
│   └── index.html        # Web UI
├── static/
│   ├── css/
│   │   └── app.css       # Styling
│   ├── js/
│   │   └── app.js        # Frontend logic
│   ├── clips/            # Output video clips
│   ├── source/           # Downloaded source videos (auto-cleanup)
│   └── thumbnails/       # Generated thumbnails
```

## 🔧 Troubleshooting

### Error: "Groq API key invalid"
- **Solusi**: Pastikan API key di `.env` sudah benar (copy ulang dari console.groq.com)

### Error: "ffmpeg tidak ditemukan"
- **Solusi**: Install FFmpeg dan pastikan ada di PATH system
- Atau set `FFMPEG_BIN` di `.env` ke path lengkap ffmpeg.exe

### Error: "yt-dlp tidak ditemukan"
- **Solusi**: Install dengan `pip install yt-dlp`
- Atau set `YTDLP_BIN` di `.env` ke path lengkap yt-dlp.exe

### Error: "Video tidak memiliki transkrip"
- **Solusi**: Video harus memiliki subtitle/caption (bisa auto-generated)
- Coba dengan video lain yang sudah memiliki subtitle

### Error: "Rate limited (429)"
- **Solusi**: App akan otomatis retry. Tunggu beberapa menit

### Error: "Model decommissioned"
- **Solusi**: Update `GROQ_MODEL` di `.env` ke model yang tersedia
- Cek: https://console.groq.com/docs/models

## 🔐 Security

⚠️ **IMPORTANT**: 
- **NEVER** commit `.env` file ke Git
- File `.env` sudah ter-ignore di `.gitignore`
- Selalu gunakan `.env.example` sebagai template
- Jangan share API key dengan orang lain

## 📊 API Endpoints

### POST `/api/analyze`
Analyze video dan dapatkan list klip yang direkomendasikan

**Request:**
```json
{
  "url": "https://youtu.be/dQw4w9WgXcQ"
}
```

**Response:**
```json
{
  "status": "success",
  "clips": [
    {
      "title": "Amazing Moment",
      "start_seconds": 10.5,
      "end_seconds": 45.3,
      "reason": "informatif/menghibur/viral",
      "duration": 34.8
    }
  ]
}
```

### POST `/api/process_batch`
Download video dan buat clips berdasarkan hasil analyze

**Request:**
```json
{
  "url": "https://youtu.be/dQw4w9WgXcQ",
  "clips": [
    {
      "title": "Amazing Moment",
      "start_seconds": 10.5,
      "end_seconds": 45.3,
      "reason": "informatif",
      "duration": 34.8
    }
  ]
}
```

**Response:**
```json
{
  "status": "success",
  "results": [
    {
      "title": "Amazing Moment",
      "file": "clip_xxx_01_Amazing_Moment.mp4",
      "url": "/static/clips/clip_xxx_01_Amazing_Moment.mp4",
      "thumbnail": "/static/thumbnails/thumb_xxx_01_Amazing_Moment.jpg",
      "duration": 34.8,
      "reason": "informatif"
    }
  ],
  "total_clips": 1,
  "skipped": 0
}
```

## 📝 Requirements

File: `requirements.txt`

```
flask
flask-cors
yt-dlp
opencv-python-headless
groq
python-dotenv
youtube-transcript-api
ultralytics
pillow
mediapipe
numpy
```

## 🤝 Contributing

Contributions welcome! Silakan buat pull request dengan improvement.

## 📄 License

Bebas digunakan untuk keperluan pribadi dan komersial.

## 📞 Support

Jika ada pertanyaan atau issue, buat issue di repository ini.

---

**Last Updated**: January 15, 2026
**Status**: Production Ready ✅
