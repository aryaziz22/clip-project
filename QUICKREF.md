# 🎯 Quick Reference - Project Clipper

## 📚 Documentation Files

| File | Purpose | Audience |
|------|---------|----------|
| [README.md](README.md) | Main documentation & features | Everyone |
| [SETUP.md](SETUP.md) | Step-by-step setup guide | First-time users |
| [SECURITY.md](SECURITY.md) | Security & deployment guide | Developers |
| [.env.example](.env.example) | Environment variable template | Everyone |

## 🚀 Quick Start

```bash
# 1. Setup (first time only)
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add your GROQ_API_KEY

# 2. Run
python app.py

# 3. Open browser
# http://localhost:5000
```

## 🔑 API Key Setup

1. Go to https://console.groq.com/keys
2. Sign up (free)
3. Copy your API key
4. Paste into `.env` file
5. Done!

## 📁 Important Files

```
.env                 ← Your private API key (⚠️ DO NOT COMMIT)
.env.example        ← Template (safe to share)
.gitignore          ← Prevents .env upload
app.py              ← Main application
requirements.txt    ← Dependencies
```

## ✅ What's Protected

- ✅ API Key: Stored in `.env`, not in source code
- ✅ Git Safety: `.env` is in `.gitignore`
- ✅ Easy Setup: `.env.example` template provided
- ✅ Documentation: Clear guides for users

## 🐛 Common Issues

| Issue | Solution |
|-------|----------|
| Module not found | Activate venv: `venv\Scripts\activate` |
| API key not working | Check `.env` file has correct key |
| FFmpeg error | Install FFmpeg or set `FFMPEG_BIN` in `.env` |
| Port 5000 in use | Change port in `app.py` |

## 📖 More Info

- Setup guide: See [SETUP.md](SETUP.md)
- Features & API: See [README.md](README.md)
- Security & deployment: See [SECURITY.md](SECURITY.md)

---

**Status**: ✅ Ready to use & share
**Last Updated**: January 15, 2026
