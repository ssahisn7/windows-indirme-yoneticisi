# windows/ — uygulama kaynağı

WIN Download Manager'ın Windows uygulaması (Python 3.12 + PySide6). Özellikler, kurulum ve tarayıcı eklentisi için kökteki [README.md](../README.md).

```bat
run.bat                  :: kaynaktan çalıştır (ilk seferde .venv kurar)
```

```powershell
.\build.ps1              # dist\WIN Download Manager\WIN Download Manager.exe + zip
.\build.ps1 -WithTools   # yt-dlp.exe ve ffmpeg.exe pakete gömülür
```

Veriler: `%APPDATA%\WIN Download Manager` · Köprü: `127.0.0.1:48213` · Native host: `local.windownloadmanager` · Firefox eklenti kimliği: `win-download-manager@local`
