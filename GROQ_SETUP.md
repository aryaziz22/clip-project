# Setup Groq API untuk Project Clipper

## Langkah-Langkah Setup

### 1. Dapatkan Groq API Key
1. Buka https://console.groq.com/keys
2. Sign up dengan Google / Email
3. Verify email Anda
4. Salin API Key yang diberikan

### 2. Update API Key di app.py
Buka file `app.py` dan cari baris:
```python
GROQ_API_KEY = "***REMOVED***"
```

Ganti dengan API key Anda:
```python
GROQ_API_KEY = "***REMOVED***"
```

### 3. Run Application
```bash
python app.py
```

Server akan berjalan di http://localhost:5000

## Info Groq API

- **Gratis**: Unlimited requests dengan rate limiting wajar
- **Cepat**: Inference 500+ tokens/second
- **Model tersedia**:
  - mixtral-8x7b-32768 (default, paling cepat)
  - llama2-70b-4096
  - llama-2-70b-chat

## Troubleshooting

### Error: "API key invalid"
- Pastikan API key sudah dikopy dengan benar
- Jangan ada spasi di awal/akhir

### Error: "Rate limited (429)"
- App akan otomatis retry
- Tunggu beberapa detik jika masih error

### Error: "Model not available"
- Groq mungkin sedang update model
- Coba refresh atau gunakan model fallback lain
