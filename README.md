Uygulama henüz beta aşamasındadır lütfen dikkate alınız.



# 🤖 Jarvis — Türkçe Masaüstü Asistanı (Windows 11)

Iron Man filmlerindeki **Jarvis**'ten ilham alan, **Türkçe konuşan**, masaüstünüzü **sürekli izleyen** ve **Abacus AI Route LLM API**'sini kullanan akıllı bir masaüstü asistanı.

Sesli komutlarınızı dinler, Türkçe sesli yanıt verir, ekranınızı analiz eder, açık uygulamaları takip eder, panoyu okur ve **Jarvis gibi proaktif öneriler** sunar. Ayrıca uygulama açıp kapatabilir, dosya işlemleri yapabilir ve sistem komutları çalıştırabilir.

---

## ✨ Özellikler

| # | Özellik | Açıklama |
|---|---------|----------|
| 1 | 🎤 **Sesli Komut** | Türkçe mikrofon girişini dinler ve metne çevirir (`tr-TR`) |
| 2 | 🔊 **Sesli Yanıt** | Türkçe Text-to-Speech ile yanıt verir (offline, SAPI5) |
| 3 | 🖥️ **Ekran İzleme** | Periyodik ekran görüntüsü alır ve LLM ile analiz eder |
| 4 | 🪟 **Sistem İzleme** | Açık uygulamaları ve pencere başlıklarını takip eder |
| 5 | ⌨️ **Input İzleme** | Klavye/mouse aktivitesini izler (gizlilik dostu sayaçlar) |
| 6 | 📋 **Clipboard** | Pano içeriğini okur ve değişimleri izler |
| 7 | 💡 **Proaktif Davranış** | Aktivitelerinizi analiz edip proaktif öneriler sunar |
| 8 | ⚙️ **Sistem Kontrolü** | Dosya işlemleri, uygulama açma/kapatma, komut çalıştırma |
| 9 | 📍 **System Tray** | Arka planda tepside çalışır, sağ tık menüsü ile kontrol |
| 10 | 🧠 **Route LLM API** | Abacus AI'ın akıllı model yönlendirme API'sini kullanır |

---

## 📋 Gereksinimler

- **İşletim Sistemi:** Windows 11 64-bit (Windows 10 da çalışır)
- **Python:** 3.9 – 3.12 ([python.org](https://www.python.org/downloads/) — kurulumda "Add Python to PATH" işaretleyin)
- **Mikrofon ve Hoparlör**
- **Abacus AI Route LLM API anahtarı** ([abacus.ai](https://abacus.ai) üzerinden alınır)
- **İnternet bağlantısı** (sesli komut tanıma ve LLM için)

---

## 🚀 Kurulum

### 1. Dosyaları indirin
Tüm proje dosyalarını bir klasöre çıkarın, örn. `C:\Jarvis\`.

### 2. (Önerilir) Sanal ortam oluşturun
```bat
cd C:\Jarvis
python -m venv .venv
.venv\Scripts\activate
```

### 3. Bağımlılıkları yükleyin
```bat
pip install -r requirements.txt
```

> **PyAudio kurulum hatası alırsanız** (mikrofon için gereklidir):
> ```bat
> pip install pipwin
> pipwin install pyaudio
> ```
> Alternatif olarak [bu adresten](https://www.lfd.uci.edu/~gohlke/pythonlibs/#pyaudio) Python sürümünüze uygun `.whl` dosyasını indirip `pip install dosya.whl` ile kurabilirsiniz.

### 4. API anahtarını ayarlayın
`config.json.example` dosyasını `config.json` olarak kopyalayın:
```bat
copy config.json.example config.json
```
Ardından `config.json` içindeki `api_key` alanını kendi anahtarınızla doldurun:
```json
"api": {
  "base_url": "https://routellm.abacus.ai/v1",
  "api_key": "BURAYA_KENDI_ANAHTARINIZI_YAZIN",
  "model": "route-llm"
}
```

**Alternatif (daha güvenli):** Anahtarı ortam değişkeni olarak tanımlayın — kod bunu önceliklendirir:
```bat
setx ABACUS_ROUTE_LLM_API_KEY "anahtariniz"
```
(Yeni bir komut penceresi açmanız gerekir.)

### 5. Bağlantıyı test edin
```bat
python main.py --test-api
```
`Sonuç: BAŞARILI ✓` görürseniz hazırsınız.

---

## 🎮 Kullanım

### Tam asistanı başlatın
```bat
python main.py
```
veya hazır toplu iş dosyasıyla:
```bat
baslat.bat
```

> 💡 **Yönetici olarak çalıştırın:** Global hotkey'ler ve klavye/mouse izleme için
> `baslat.bat` dosyasına sağ tıklayıp **"Yönetici olarak çalıştır"** seçin.

Başladığında Jarvis tepside (system tray) bir simge olarak belirir ve sizi sesli selamlar.

### Sesli komut verme
1. **"Jarvis"** deyin (uyandırma kelimesi).
2. Jarvis "Efendim?" diye yanıt verir.
3. Komutunuzu söyleyin, örn:
   - *"Not defterini aç"*
   - *"Chrome'u kapat"*
   - *"Ekranda ne var, analiz et"*
   - *"Masaüstünde 'Proje' adında bir klasör oluştur"*
   - *"Hava durumu sitesini aç"*
   - *"Sistem durumunu söyle"*

### Hotkey'ler (varsayılan)
| Hotkey | İşlev |
|--------|-------|
| `Ctrl + Shift + J` | Asistanı **aktif / pasif** yap |
| `Ctrl + Shift + Space` | **Bas-konuş** (uyandırma kelimesi olmadan komut ver) |
| `Ctrl + Shift + Q` | Asistanı **kapat** |

### System Tray menüsü
Tepsi simgesine sağ tıklayın:
- **Aktif/Pasif** — proaktif izlemeyi aç/kapat
- **Ekranı Analiz Et** — anlık ekran analizi
- **Durumu Göster** — CPU/RAM ve aktif pencere bilgisi
- **Çıkış** — asistanı kapat

### Konsol modu (mikrofon olmadan deneme)
Komutları klavyeden yazarak test edebilirsiniz:
```bat
python main.py --console
```

---

## ⚙️ Yapılandırma (`config.json`)

| Bölüm | Anahtar | Açıklama |
|-------|---------|----------|
| `api` | `base_url` | Route LLM uç noktası (`https://routellm.abacus.ai/v1`) |
| `api` | `api_key` | Abacus AI API anahtarınız |
| `api` | `model` | Model kimliği (`route-llm` = otomatik yönlendirme) |
| `assistant` | `wake_word` | Uyandırma kelimesi (varsayılan: `jarvis`) |
| `assistant` | `language` | Konuşma tanıma dili (`tr-TR`) |
| `assistant` | `tts_rate` | Konuşma hızı |
| `assistant` | `personality` | Jarvis'in kişilik/sistem komutu |
| `hotkeys` | `toggle_active` / `push_to_talk` / `quit` | Kısayol tuşları |
| `monitoring` | `screen_capture_interval_seconds` | Ekran görüntüsü alma sıklığı |
| `monitoring` | `enable_*` | İzleme modüllerini aç/kapat |
| `proactive` | `enabled` | Proaktif önerileri aç/kapat |
| `proactive` | `min_seconds_between_suggestions` | Öneriler arası minimum süre |
| `security` | `allow_system_commands` | Sistem komutlarına izin |
| `security` | `allow_file_operations` | Dosya işlemlerine izin |
| `security` | `confirm_destructive_actions` | Silme/kapatma için onay iste |
| `security` | `command_whitelist_only` | Sadece `allowed_commands` çalışsın |
| `logging` | `log_inputs` | Tuş içeriğini logla (varsayılan: **kapalı**) |

---

## 🔊 Türkçe Ses (TTS) Kurulumu

Daha doğal Türkçe seslendirme için Windows'a Türkçe ses paketi ekleyin:

1. **Ayarlar → Zaman ve Dil → Dil ve Bölge** → Türkçe dilini ekleyin.
2. **Ayarlar → Erişilebilirlik → Anlatıcı / Konuşma** → Türkçe ses (örn. *Microsoft Tolga*) indirin.
3. Jarvis otomatik olarak Türkçe sesi seçecektir.

Türkçe ses bulunamazsa varsayılan ses kullanılır (İngilizce telaffuzlu olabilir).

---

## 🏗️ Proje Yapısı

```
jarvis_desktop_assistant/
├── main.py                     # Giriş noktası (--test-api, --console)
├── baslat.bat                  # Windows başlatıcı
├── config.json.example         # Örnek yapılandırma
├── requirements.txt            # Python bağımlılıkları
├── README.md                   # Bu dosya
└── jarvis/
    ├── config.py               # Yapılandırma yükleyici
    ├── logger.py               # Loglama
    ├── llm_client.py           # Route LLM API istemcisi (metin + görsel)
    ├── speech.py               # Türkçe STT + TTS
    ├── screen_monitor.py       # Ekran görüntüsü + periyodik izleme
    ├── system_monitor.py       # Pencere/uygulama/sistem izleme
    ├── input_monitor.py        # Klavye/mouse aktivite izleme
    ├── clipboard_monitor.py    # Pano okuma/izleme
    ├── system_control.py       # Uygulama/dosya/komut kontrolü
    ├── agent.py                # LLM tabanlı eylem ajanı (JSON protokolü)
    ├── proactive.py            # Proaktif öneri motoru
    ├── tray.py                 # System tray simgesi + menü
    └── assistant.py            # Ana orkestratör
```

---

## 🧠 Nasıl Çalışır?

1. **Dinleme:** `speech_recognition` mikrofonu sürekli dinler; "Jarvis" kelimesini algılayınca komut moduna geçer.
2. **Bağlam toplama:** Aktif pencere, açık uygulamalar, pano içeriği, sistem istatistikleri ve boşta kalma süresi toplanır.
3. **Karar:** Komut + bağlam, **Route LLM API**'ye gönderilir. LLM, yapısal bir **JSON eylem** döndürür (`speak` + `action` + `params`).
4. **Yürütme:** `agent.py` eylemi `SystemController` üzerinden güvenlik kurallarına uygun şekilde çalıştırır.
5. **Yanıt:** `pyttsx3` ile Türkçe sesli yanıt verilir.
6. **Proaktiflik:** Arka plan döngüsü bağlamı periyodik analiz eder ve uygun gördüğünde Jarvis gibi öneri sunar.

---

## 🔐 Güvenlik ve Gizlilik

- **Tuş kaydı (keylog) varsayılan olarak KAPALIDIR.** Yalnızca aktivite sayaçları tutulur. `logging.log_inputs` ile açılabilir.
- **Yıkıcı işlemler** (dosya silme, kapatma, yeniden başlatma) varsayılan olarak **sözlü onay** gerektirir.
- Sistem komutlarını tamamen kapatmak için `security.allow_system_commands = false` yapın.
- Sadece belirli komutlara izin vermek için `command_whitelist_only = true` ve `allowed_commands` listesini kullanın.
- `config.json` API anahtarınızı içerir; **paylaşmayın** (`.gitignore` ile sürüm kontrolünden hariç tutulmuştur).
- Ekran görüntüleri analiz için Route LLM API'ye gönderilir. Hassas içerikte ekran izlemeyi kapatın (`enable_screen_monitor = false`).

---

## 🩺 Sorun Giderme

| Sorun | Çözüm |
|-------|-------|
| `PyAudio` kurulmuyor | `pip install pipwin && pipwin install pyaudio` |
| Mikrofon algılanmıyor | Windows ses ayarlarından mikrofon iznini kontrol edin |
| Hotkey çalışmıyor | Uygulamayı **yönetici olarak** çalıştırın |
| Klavye/mouse izlenmiyor | Yönetici hakları gerekir |
| Türkçe ses gelmiyor | Windows'a Türkçe ses paketi ekleyin (yukarıdaki bölüm) |
| `API anahtarı geçersiz` | `config.json` veya `ABACUS_ROUTE_LLM_API_KEY` değerini kontrol edin |
| Sesli komut anlaşılmıyor | İnternet bağlantınızı ve mikrofon seviyesini kontrol edin |
| Tepsi simgesi görünmüyor | `pystray` ve `Pillow` kurulu mu kontrol edin |

Detaylı hata kayıtları için `logs/jarvis.log` dosyasına bakın.

---

## 📝 Notlar

- Bu uygulama **Windows 11 64-bit** için tasarlanmıştır. Bazı özellikler (global hotkey, pencere izleme, SAPI5 ses) Windows'a özgüdür.
- Sesli komut tanıma için Google Web Speech API kullanılır (internet gerekir). Tamamen offline çözüm için `vosk` entegre edilebilir.
- Eksik kütüphaneler uygulamayı çökertmez; ilgili özellik otomatik devre dışı kalır ve log'a yazılır.

---

## 📄 Lisans

Kişisel kullanım için serbestçe değiştirilebilir. Abacus AI Route LLM API kullanımı, Abacus AI hizmet şartlarına tabidir.

---

**Jarvis hizmetinizde, efendim.** 🫡
