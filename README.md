# WIN Download Manager

Windows için çok bağlantılı indirme yöneticisi (**Python 3.12 + PySide6**). Tarayıcı eklentisiyle indirmeleri yakalar, video indirir. Linux/sunucu sürümü: [linux-indirme-yoneticisi](https://github.com/ssahisn7/linux-indirme-yoneticisi).

## Özellikler

**İndirme**
- 1–16 bağlantılı parçalı indirme (HTTP Range); `429/503`'te bağlantı sayısı düşer ve `Retry-After`'a uyulur, Range yoksa tek akış. İndirme sonunda bütünlük kontrolü.
- Duraklat/sürdür; parça durumu `downloads.json`'da tutulur, uygulama yeniden açılınca kaldığı yerden devam eder.
- Liste dosyası bozulursa son sağlam açılıştaki yedekten (`downloads.bak`) geri yüklenir; bozuk dosya `downloads.bozuk-*.json` olarak saklanır ve o durdukça yarım dosyalar silinmez.
- Hız sınırı (süren indirmelere anında uygulanır), zamanlayıcı (her gün başlat/duraklat; bitince çık, uyku, kapat), pano izleme, kategoriler, arama, silerken Geri Dönüşüm Kutusu'na taşıma.
- Video: yt-dlp + ffmpeg (+ YouTube için deno). Ayarlar ▸ Video'dan resmi sürümler SHA-256 doğrulamasıyla kurulur. Video ve ses aynı anda çok bağlantıyla iner. İptal/silmede yt-dlp geçici dosyaları (`.part`, `.ytdl`) silinir. Ayrıntı penceresinde sade Türkçe günlük, *Teknik ayrıntıları göster* ile ham hali.
- **Şifreli DNS (Ayarlar ▸ Genel, varsayılan kapalı):** ağın DNS'i YouTube gibi siteleri kısıtlıyorsa uygulama ve yt-dlp adresleri Cloudflare'den (1.1.1.1, HTTPS) sorar; ulaşılamazsa sistem DNS'i kullanılır. Sistem ayarları değişmez. Migurdex'in kendi süreci kapsam dışıdır.
- Windows ile başlatma, indirilen dosyaya "Web'den indirildi" işareti (SmartScreen), ilk açılışta masaüstü kısayolu.

**Tarayıcı eklentisi** (Chrome, Edge, Brave, Opera, Opera GX, Firefox)
- İndirmeleri yakalar; uygulama kapalıysa onu başlatır (native messaging). Uygulama indirmeyi alamazsa (tek kullanımlık bağlantı, IP başına tek bağlantı) indirme tarayıcıda kesintisiz sürer.
- Yan panel `Alt+Shift+D`, sayfa videosu `Alt+Shift+V`; medya kartlarında video önizlemesi, oynatıcıda seçili ses/altyazı dili, son 200 indirme.
- Site kuralları: alan adına göre dosya adı şablonu (`{title}`, `{name}`, `{host}`), alt klasör, tercih edilen ses/altyazı dili. Altyazı yakalama (WebVTT/JSON → SRT).
- Sağ tık ▸ *Bu sayfadaki tüm dosyaları indir…*: sayfadaki dosya bağlantılarını (arşiv, belge, müzik, video…) türe göre süzüp toplu indirme (**Site Yakalayıcı**). Uygulamanın araç çubuğundan adres yazarak da taranabilir; ama giriş isteyen, JavaScript ile çizilen ya da bot korumalı (Cloudflare) sayfaları yalnız tarayıcıdaki sağ tık taraması görür. Filtrede gizlenen bağlantı sayısı pencerede yazar.
- *Farklı indir*'de ikinci motor olarak tarayıcı içi FFmpeg/WASM: 256 MB'a kadar doğrudan medya ve tamamlanmış HLS (canlı, şifreli, ayrı ses akışlı HLS için masaüstü motoru).
- Eklenti uygulamanın dilini kullanır ve uygulamanın yeni sürümünü görünce kendini yeniden yükler.

Türkçe/İngilizce arayüz. Telemetri yok; yerel köprü (`127.0.0.1:48213`) yalnız eklentiden gelen istekleri kabul eder.

## Kurulum

[Releases](../../releases) sayfasından `WIN Download Manager <sürüm> Windows.zip`'i indirip açın, `WIN Download Manager.exe`'yi çalıştırın. Klasör taşınabilir; yazılabilir bir yerde olmalı (Program Files değil, yoksa güncelleme kurulamaz). Klasörü taşıdıktan sonra uygulamayı bir kez açmak tarayıcı kaydını yeni yola günceller.

Kaynaktan çalıştırma ve derleme (`windows/` içinde):

```bat
run.bat                   :: ilk seferde .venv kurar
.\build.ps1               :: dist\WIN Download Manager\...exe + zip
.\build.ps1 -WithTools    :: yt-dlp ve ffmpeg pakete gömülü (~220 MB ek)
```

| Ne | Nerede |
|---|---|
| Ayarlar, indirme listesi, araçlar, disk.log | `%APPDATA%\WIN Download Manager\` |
| İndirmeler | `İndirilenler\WIN Download Manager` |
| Eklenti klasörleri | `İndirilenler\WIN Download Manager\Browser Plugins\<Tarayıcı>` |

**Eklentiyi yükleme:** Ayarlar ▸ Tarayıcı ▸ *Dosyaları hazırla* → *Eklentiler sayfasını aç* → *Geliştirici modu* → *Paketlenmemiş öğe yükle* → ilgili klasör. Firefox: *Kalıcı eklentiyi kur* düğmesi Mozilla imzalı eklentiyi son Release'ten açar; Firefox yalnız indirirse `about:addons` ▸ dişli ▸ *Dosyadan eklenti kur…*. Yeni sürümleri Firefox kendisi alır.

Güncelleme için GitHub hesabı ya da token gerekmez.

## Disk koruması

Yeni indirme, bittiğinde en az **20 GB** boş kalacaksa başlar. Durunca boş alan **40 GB**'ı geçene kadar bekler, 5 dakikada bir bakar. Boş alan **5 GB**'ın altına inerse süren indirmeler yarım dosyalarıyla sıraya döner.

- Eşikler `settings.json`'dadır: `diskStopGB`, `diskResumeGB`, `diskCriticalGB`, `diskCheckSeconds`. Uygulama kapalıyken değiştirin.
- Kayıtlar: `%APPDATA%\WIN Download Manager\disk.log`.

## Uygulama içi güncelleme

Yeni Release çıkınca ana pencerede yeşil **Güncelleme var** düğmesi görünür; açılışta ve 6 saatte bir bakılır. Seçenekler: *Şimdi kur*, *İndirmeler bitince kur*, *Sonra*.

- Exe'yi `v*` etiketinde GitHub Actions derler (`.github/workflows/release.yml`) ve Release'e ekler; derleme bitmeden güncelleme görünmez.
- Uygulama kapanınca `%APPDATA%\WIN Download Manager\update\guncelle.cmd` yeni dosyaları kurulum klasörüne kopyalar. `tools\` ve sizin dosyalarınız kalır.
- Eski kopya `update\yedek`'te durur; kopyalama başarısız olursa geri konur. Ardından uygulama yeniden açılır.
- Kaynaktan (`run.bat`) çalışırken kaynak zip'i `windows/ Extension/ tests/` klasörlerini değiştirir; `windows/.venv` ve `windows/tools` yerinde kalır.

## Proje yapısı

```
Extension/        tarayıcı eklentisi
firefox/          imzala.py · updates.json (Firefox eklentisinin imzası ve güncellemesi; imzalı xpi her Release'e eklenir)
windows/mcdm/     segmented (motor) · store (kuyruk) · fastvideo · video · grabber (Site Yakalayıcı) · scheduler
                  handoff (taşıma) · diskguard · updater · server (köprü) · nativehost (kayıt defteri) · ui/
windows/tests/    Python testleri        tests/   eklenti testleri (node)
.github/workflows/release.yml            etiketle exe derlemesi
```

Sürüm notları [Releases](../../releases) sayfasında. Uygulama ve eklenti aynı sürüm numarasını taşır.

## Lisans

MIT, telif ssahisn7 — [LICENSE](LICENSE). Eklentideki `@ffmpeg/core` GPL-2.0-or-later (`Extension/vendor/`). Diğer bileşenler: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Anime özellikleri (isteğe bağlı)

Varsayılan olarak kapalıdır; indirme yöneticisi bunlar olmadan da eksiksiz çalışır. Uygulama hiçbir içerik barındırmaz; adı geçen sitelerle bağlantısı yoktur. İndirdiğiniz içeriğin telif haklarına ve sitelerin kullanım koşullarına uymak size aittir.

### Anime sezonları

**Aç/kapa:** Ayarlar ▸ Genel ▸ *Anime özellikleri*. Yeni kurulumda kapalıdır; açılınca Anime Siteleri sekmesi, *Sezonlar / Softsub* ve *Anime listesi* düğmeleri ve eklentinin anime sitelerindeki *Sezon indir* panelleri görünür. Kapalıyken uygulama anime isteklerini (sezon kuyruğu, Anizium araması, AnimeciX/TürkAnime) reddeder, eklenti de sezon kuyruğunu yoklamaz. 1.7.34'ten önce kurulmuş uygulamalarda açık kalır.

**Başlatma**
- **Anizium:** bölüm sayfasındaki *Sezon indir + softsub* düğmesi; sezonları, kayıt kökünü, kaliteyi ve altyazı dilini seçin. Eklenti kendi sekmesinde bölümleri açıp video ve altyazıyı yakalar; tarayıcı açık olmalı.
- **AnimeciX:** sezon sayfasındaki düğme; kaynak sırası sitenin seçimi → Tau Video → OK.ru, hiçbiri yoksa bölüm denenenler yazılarak atlanır.
- **TürkAnime arşivi:** Ayarlar ▸ Anime Siteleri'nden bu bilgisayara kurulur; arşivdeki *Sezon indir* ile başlar. Sezon boyunca aynı fansub'da kalınır.
- TürkAnime'deki video kalite eşiğinin (varsayılan 1080p) altındaysa önce Anizium (4K yoksa 1080p), sonra AnimeciX denenir; daha iyisi yoksa TürkAnime'deki iner.
- **Migurdex (son durak):** AnimeciX / TürkAnime'de bölüm 1080p'nin altındaysa ya da hiç yoksa [Migurdex](https://github.com/roxyrekt/Migurdex)'in siteleri denenir (Anizium ve AnimeciX hariç). Hiçbir yerde 1080p yoksa en yüksek kalite iner, eşitse AnimeciX/TürkAnime'deki. Kaynaklar indirilmeden önce sınanır: listelenip inmeyen (HTTP 400/403, video yerine sayfa) kaynaklar elenir. Migurdex Ayarlar ▸ Anime Siteleri ▸ *Migurdex* ▸ *Kur* ile kurulur/güncellenir (resmi GitHub sürümü, `sha256sums.txt` ile doğrulanır, `%LOCALAPPDATA%\Migurdex`); uygulama API'sini gerekince yalnız 127.0.0.1:7045'te başlatır. Ayarlar ▸ Anime Siteleri'nden kapatılabilir.

**Anizium kaynak sırası:** seçilen kalitede MP4 (ör. 4K) → 2K MP4 → 1080p MP4 → HLS → *Beta*.
- Sonraki kaynağa yalnız gerçek aktarım hatasında geçilir (HTTP 4xx/5xx, kopma, zaman aşımı, atlanan HLS parçası); disk dolu gibi hatalar kaynağı değiştirmez.
- Düşüş yalnız o bölüm içindir; sonraki bölüm yine ilk kaliteden başlar. HLS ve Beta en fazla 1080p'dir.
- Kalitesi doğrulanamayan bağlantı seçilmez; yedek kaynağın çıktısı ffprobe ile (MP4, süre, çözünürlük, ses) doğrulanır.

**Bir bölüm sezonu durdurmaz**
- Kaynakların hepsi hata verirse ya da 5 dakikada yakalama gelmezse bölüm atlanır, sezon sürer.
- Atlananlar en sonda bir kez daha, yarım dosyadan devam ederek denenir; yine olmazsa "Hata" olur.
- Art arda 3 bölüm atlanırsa (site, oturum veya tarayıcı sorunu) sezon duraklar ve sebebini yazar.
- Disk yüzünden duran sezon, yer açılınca kendiliğinden sürer.

**Dosyalar:** `<kök>/<Dizi>/Sezon N/` altında `Dizi - S01E01 [2160p.original].mp4` ve aynı adlı `.srt`. Var olan dosyanın üzerine yazılmaz. Uzun adlarda bölüm numarası korunur. Sezon 0 (özel bölümler) ve 0. bölümler desteklenir.

**Softsub (isteğe bağlı, varsayılan kapalı):** Video ve SRT bitince FFmpeg görüntü/sesi yeniden kodlamadan altyazılı MKV yapar. Kaynaklar `Kaynak/`, çıktılar `Softsub/` altında kalır. Yaklaşık bir video boyutu ek alan ister. Yarım `.pending-*.mkv` dosyaları korunur. Bitmiş sezonlara sonradan *Seçilenlere softsub yap* ile uygulanabilir; bunun için tarayıcı gerekmez.

**Sezonlar penceresi**
- *Duraklat*, *Sürdür / yeniden dene*, *Öne al / şimdi başlat*, *Sezonu iptal et*. İptal yarım parçaları siler, biten video/SRT/MKV kalır.
- Hatalı bölümde sağ tık ▸ *AnimeciX'te dene* / *TürkAnime arşivinde dene*.
- *Tamamlanan videoları şuraya taşı* açıksa AnimeciX / TürkAnime bölümleri de `<klasör>/<Dizi>/Sezon N/` düzeniyle taşınır; bu klasörün içine inen dosya yeniden taşınmaz.
- *Konumu güncelle…*: taşınmış kaynak dosyaları yeniden bulur.
- Sezon bitince toplam boyut bildirimde ve listede görünür.
- 50+ bölümlü sezonda varsayılan tek bağlantıdır. Bir sezon en fazla 999 bölüm olabilir.

**Eklenti güncellenince** tarayıcıda eklentiyi yeniden yükleyip açık dizi sayfasını yenileyin.

### Anime listesi

Araç çubuğu ▸ *Anime listesi*. Markdown tablodaki animeler Anizium'da sırayla aranır, her birinin bütün sezonları kuyruğa girer, bitince sıradakine geçilir.

- **Dosya:** `| # | Anime Adı | TV | OVA | Film | Notlar |` satırları; *Listeyi içe aktar…* ile eklenir, aynı ad iki kez eklenmez. Ad içindeki parantez (`Enen no Shouboutai (Fire Force)`) ikinci arama adı olur.
- **Eşleşme:** İngilizce ad ve TMDB numarası AnimeciX'ten alınır (Anizium İngilizce ad kullanır). Tam eşleşme yoksa satır *Seçim bekliyor* olur, liste sıradakiyle sürer; *Seç…* ile seçin ya da *Arama adı…* ile başka ad deneyin (verilen adın yanında listedeki ad da aranır).
- **AnimeciX'te ara / TürkAnime'de ara:** Anizium'da olmayan anime bu sitelerde aranır; bulunan sezonlar AnimeciX kuyruğuna girer (`<Dizi>/Sezon N`, sitenin en iyi kalitesi) ve Sezonlar penceresinde görünür. TürkAnime'de dizinin sayfası, numaralı sezonları (`-2nd-season`, `-season-2`, `-2`, `-r`, `-s`) ve OVA/özel sayfaları kendiliğinden iner; part'lar, yan seriler ve filmler *Seç…* ile eklenir. Atlanan bölüm sayısı bitince *Not* sütununa yazılır.
- **Anizium'da yoksa kendiliğinden** AnimeciX, TürkAnime, Migurdex sırayla aranır; ilk tam eşleşmede başlar, hiçbirinde yoksa bulunan yakın seriler *Seç…*'e gelir. *Migurdex'te ara* düğmesi yalnız Migurdex'te aratır.
- **TürkAnime'de çalışan kaynak yoksa** (yalnız Sibnet/Uqload) bölüm atlanmaz, AnimeciX'te aranır (anime listesinden geldiyse onun adlarıyla da); orada da yoksa iki sitenin nedeni yazılarak atlanır. Arşivde numarasız bölümler (OVA, özel) son numaralı bölümden sonra sırayla numaralanır.
- **Sıra listesi:** Animenin Anizium sayfasındaki "Sıra" okunur. Filmler ve "Ana Hikayeden Bağımsız" OVA'lar Sıra düzeniyle bütün listenin **en sonunda** iner. Ana hikâyeye bağlı ayrı seriler (Shippuden, Boruto) kendiliğinden inmez, *Seç…* ile eklenir. Başlamış ya da bitmiş satırda *Sırayı oku* eksik parçaları ekler, inenlere dokunmaz.
- **Seçimi geri al…:** Yanlışlıkla seçilen serinin sezonları kuyruktan çıkar, seri *Seç…* listesine döner (en sonda kendiliğinden inmez). İnmeye başlamış seri geri alınmaz; Sezonlar penceresinden iptal edilir.
- **Düğmeler:** *Yeniden dene*, *Atla*, *Az bölümlü önce* (bekleyenleri bölüm sayısına göre dizer), *Yukarı/Aşağı*, *Sil* (dosyalara dokunmaz).
- **Başlat/Duraklat:** *Duraklat* listenin kuyruktaki sezonlarını da durdurur; *Başlat* yalnız kendi durdurduklarını sürdürür. Liste duraklatılmışsa durum satırında "LİSTE DURAKLATILDI" yazar.
- Liste dosyası varsayılan olarak `Downloads\animetakip\Anime_Listesi.md`'de aranır. Liste sezonları softsub yapmaz (MP4 + SRT). Tarayıcı yanıt vermezse arama 10 dakika sonra yeniden denenir.

### Diğer

- *Tümünü Duraklat / Sürdür* AnimeciX ve TürkAnime kuyruğunu da kapsar.
- Modüller (`windows/mcdm/`): seasons · animelist · anizium_lookup · animecix · turkanime · migurdex · tka_local
