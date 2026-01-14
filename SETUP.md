# 🛠️ Setup Guide - Project Clipper

Panduan lengkap setup Project Clipper dari awal.

## 📋 Prerequisites

Pastikan sudah install:
- Python 3.9+ ([Download](https://www.python.org/downloads/))
- Git ([Download](https://git-scm.com/))
- FFmpeg ([Download](https://ffmpeg.org/download.html))

## Step-by-Step Setup

### 1. Clone Repository

```bash
git clone <repository-url>
cd "TIF 22/Project Clipper"
```

### 2. Buat Virtual Environment

```bash
# Create venv
python -m venv venv

# Activate venv (Windows)
venv\Scripts\activate

# Activate venv (macOS/Linux)
source venv/bin/activate
```

Setelah activated, prompt Anda akan berubah menjadi:
```
(venv) F:\TIF 22\Project Clipper>
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

Ini akan install semua packages yang diperlukan termasuk:
- Flask (web framework)
- Groq (API client)
- OpenCV (video processing)
- YOLO (object detection)
- MediaPipe (face detection)
- Dan lainnya...

### 4. Setup Groq API Key

#### A. Dapatkan API Key Gratis

1. Buka https://console.groq.com/keys
2. Click "Sign Up" → Sign up dengan Google atau Email
3. Verify email Anda
4. Setelah verified, Anda akan dapat API key gratis (unlimited requests)
5. Copy API key Anda

#### B. Setup .env File

1. Di folder project, cari file `.env.example`
2. Copy dan rename menjadi `.env`:
   ```bash
   cp .env.example .env
   ```

3. Edit file `.env` dengan text editor:
   ```bash
   GROQ_API_KEY=***REMOVED***
   GROQ_MODEL=llama-3.3-70b-versatile
   ```

4. Ganti `***REMOVED***` dengan API key Anda yang sudah dicopy
5. Save file

**⚠️ IMPORTANT**: 
- `.env` file tidak akan di-upload ke GitHub (sudah di .gitignore)
- Ini adalah tempat aman menyimpan API key pribadi Anda

### 5. Install FFmpeg

#### Windows (Recommended: Chocolatey)

```bash
# Jika sudah punya Chocolatey
choco install ffmpeg

# Atau download manual dari https://ffmpeg.org/download.html
# Extract ke C:\ffmpeg
# Tambahkan C:\ffmpeg\bin ke System PATH
```

#### macOS

```bash
brew install ffmpeg
```

#### Linux (Ubuntu/Debian)

```bash
sudo apt-get update
sudo apt-get install ffmpeg
```

### 6. Verify Setup

```bash
# Test FFmpeg
ffmpeg -version

# Test yt-dlp
python -m yt_dlp --version

# Test Groq
python -c "from groq import Groq; print('✓ Groq installed')"
```

Semuanya harus show `✓` jika sudah benar.

### 7. Run Application

```bash
python app.py
```

Anda akan melihat output seperti:

```
[*] Loading YOLOv8 model...
[*] YOLO model loaded successfully
[*] Loading MediaPipe Face Detection...
[*] MediaPipe Face Detection loaded successfully
AI Auto-Clipper Running on http://localhost:5000
 * Running on http://127.0.0.1:5000
```

### 8. Open di Browser

Buka http://localhost:5000 di browser Anda.

## 🧪 Testing

### Test 1: Check API Key

```bash
python -c "
from dotenv import load_dotenv
import os
load_dotenv()
key = os.getenv('GROQ_API_KEY')
print(f'API Key: {key[:10]}...' if key else 'No API key!')
"
```

### Test 2: Check Groq Connection

```bash
python -c "
from groq import Groq
import os
from dotenv import load_dotenv

load_dotenv()
client = Groq(api_key=os.getenv('GROQ_API_KEY'))
response = client.chat.completions.create(
    model='llama-3.3-70b-versatile',
    messages=[{'role': 'user', 'content': 'hello'}],
    max_tokens=50
)
print('✓ Groq API works!')
print(f'Response: {response.choices[0].message.content[:100]}')
"
```

### Test 3: Check Video Download

```bash
python -c "
import subprocess
result = subprocess.run(['yt-dlp', '--version'], capture_output=True)
print('✓ yt-dlp works!' if result.returncode == 0 else '✗ yt-dlp error')
"
```

## 🐛 Troubleshooting

### Problem: "ModuleNotFoundError: No module named 'flask'"

**Solution**: Pastikan venv sudah activated:
```bash
venv\Scripts\activate  # Windows
source venv/bin/activate  # macOS/Linux
```

### Problem: "GROQ_API_KEY not found"

**Solution**: Pastikan:
1. File `.env` sudah dibuat (bukan `.env.example`)
2. API key sudah diisi dengan benar
3. Tidak ada space di awal/akhir API key

### Problem: "ffmpeg: command not found"

**Solution**: 
1. Install FFmpeg dari https://ffmpeg.org/download.html
2. Add ke PATH system atau set `FFMPEG_BIN` di `.env`

### Problem: "Port 5000 already in use"

**Solution**: Change port di `app.py`:
```python
app.run(debug=True, port=5001)  # Change 5000 to 5001
```

## 📦 File Structure Setelah Setup

```
Project Clipper/
├── .env                    # ← Created by you, contains API key
├── .env.example           # ← Template (safe to share)
├── .gitignore             # ← Prevents .env upload
├── README.md              # ← Main documentation
├── SETUP.md              # ← This file
├── app.py                # ← Main application
├── requirements.txt       # ← Dependencies list
├── venv/                 # ← Virtual environment folder
├── static/
├── templates/
└── yolov8n.pt
```

## ✅ Checklist Setup

- [ ] Python 3.9+ installed
- [ ] Git installed
- [ ] FFmpeg installed
- [ ] Repository cloned
- [ ] venv created
- [ ] venv activated
- [ ] requirements.txt installed
- [ ] Groq API key obtained
- [ ] .env file created with API key
- [ ] `python app.py` runs without error
- [ ] http://localhost:5000 accessible

## 🚀 Next Steps

Setelah setup berhasil:
1. Buka http://localhost:5000
2. Paste YouTube video URL
3. Click "Analyze"
4. Review clips yang terdeteksi
5. Click "Download Clips"
6. Enjoy your AI-generated clips! 🎬

## 📞 Need Help?

- Check README.md untuk dokumentasi lengkap
- Baca error messages dengan teliti
- Coba test commands di Troubleshooting section
- Check console output untuk debugging info

---

**Setup Time**: ~5-10 menit
**Status**: Ready to use! ✅
