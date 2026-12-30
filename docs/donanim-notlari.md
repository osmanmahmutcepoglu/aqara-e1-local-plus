# Donanım, yazılım ve tersine mühendislik notları

[English](donanim-notlari.en.md) | **Türkçe**

Aqara Camera E1 (CH-C01E, `lumi.camera.acn006`), yazılım **4.5.20_0020**. Adresler yalnızca bu sürüm için geçerlidir. Bilgilerin
büyük bölümü Fabian Knaack'ın çalışmasıdır; görüntü ayarları, ağ yolu, hareket ve kayıt bölümleri bu projede eklendi.

Bu sayfa kamerayı kurcalamak isteyenler içindir. Yalnızca kullanacaksanız okumanız gerekmez.

## Kart ve bağlantı noktaları
- Ana kart `YuYan-MAIN-01A-2`; ara kart `YuYan-JB-01A-1` (USB-C, motor sürücüleri, hoparlör, reset, ışık).
- **UART** (seri bağlantı) ana kartın sol altındadır, soldan sağa **RX · TX · GND**. 115200 8N1, **3,3 V**. VCC'yi bağlamayın.
- İşlemci SigmaStar **Infinity6E** (`SSC012B-S01A`), Linux 4.9.84, U-Boot 2015.01.
- Bellek 128 MiB SPI NAND (`EF AA 21`), blok 128 KiB, sayfa 2048.
- Wi-Fi ve Bluetooth USB'ye bağlı **BL616**'dır. Sürücüsü olmadığı için OpenIPC pratik bir seçenek değildir.

### Bellek bölümleri
```
mtd0 IPL0 · mtd1 IPL_CUST0 · mtd2 IPL_CUST1 · mtd3 UBOOT0 · mtd4 UBOOT1 · mtd5 ENV0
mtd6 KERNEL0 · mtd7 KERNEL1 · mtd8 ROOTFS0 · mtd9 ROOTFS1
mtd10 FAC  (Wi-Fi MAC + radyo ayarı: her cihaza özel, YEDEKLEYİN)
mtd11 RES · mtd12 UBI (/data, /config, /misc: yazılabilir bölüm)
```

## Ağ portları
**8554** RTSP · **40507** HomeKit · **54324** Lumi yerel protokolü · **5353** mDNS · **25309** · **23** Telnet (bizim eklediğimiz) ·
**8099** kayıt okuyucu (bizim eklediğimiz).

## İçeri giriş yolu
- Reset basılıyken güç verilince U-Boot, FAT32 karttaki `uboot.bin` / `linux.bin` / `rootfs.bin` dosyalarını yazar. Yalnızca CRC32
  denetlenir; imza ve şifreleme yoktur. Sürekli yeniden başlayan kamerada bile çalışır.
- `/etc/init.d/S90app`, varsa `/data/scripts/post_init.sh` dosyasını çalıştırır. `/data` yazılabilir olduğundan eklediklerimiz
  yazılım güncellemesinden sonra da kalır.
- **İki sistem bölümü vardır.** Yazma, kullanılmayan bölüme yapılır ve o bölüm etkinleşir. Bu yüzden iki kez yazılır.
- `persist.app.debug_log=true` olunca günlükler `/tmp/mdlog.txt`, `/tmp/bmlog.txt`, `/tmp/aulog.txt` dosyalarına yazılır ve RTSP sabit
  `admin/123456` girişiyle açılır. Kapalıyken günlük tutulmaz, RTSP şifresi her açılışta rastgeledir.

### Telnet için çözülen sorunlar
- `/etc/passwd` salt okunur bir dosyaya bağlıydı; gerçek dosyayla değiştirildi.
- `/dev/ptmx` yoktu; Telnet bağlantıyı kabul edip hemen düşürüyordu. `mknod /dev/ptmx c 5 2` ile çözüldü.

## Yazılım dosyasının biçimi
OTA dosyası = 104 baytlık `LMFW` başlığı + `linux.bin` ve `rootfs.bin` içeren tar. Her birinin başında 16 baytlık Lumi başlığı (imza,
CRC32, uzunluk) vardır; `rootfs.bin` içindeki asıl veri XZ sıkıştırmalı squashfs'tir (128 KiB blok).

## Motor: `/dev/mi_motor`
```c
struct mi_motor_msg    { int32 x, y, x_step, y_step, span_x, span_y; uint8 last_x_dir, last_y_dir; }; // 28 bayt
struct mi_motor_status { int32 h_active, h_direction, v_active, v_direction, x, y, x_step, y_step; }; // 32 bayt
```
| ioctl | Ne yapar |
|---|---|
| `0x00006D02` | başlatma / kalibrasyon |
| `0x00006D08` | yumuşak durdurma |
| `0xC01C6D01` | **verilen açıya git** |
| `0xC01C6D05` | konumu oku |
| `0xC0206D07` | durumu oku |
| `0xC0086D09` | kayıtlı konumu geri yükle |
| `0xC01C6D0C` | dişli boşluğunu gideren eşzamanlı hareket |

- `span` yarım adım başına mikrosaniyedir (1000..10000, orijinali 10080; 5000 sorunsuz).
- Birim derecedir. Artı yöndeki yatay hareket görüntüyü sola kaydırır.
- Hareket sürerken verilen ikinci komut yok sayılır; önce durdurmak gerekir.
- Takip programı açılışta konumu `persist.app.camera_ai_ptz_recall_post` (`"x:y"`) değerinden alır. Köprü her hareketten sonra bunu yazar.

## İç mesaj yolu
- **`/tmp/miio_agent.socket`**: programların birbiriyle konuştuğu yer (SOCK_SEQPACKET, sonu NUL olan JSON).
- **Takibi internetsiz başlatma:**
  `{"method":"ai.event","params":{"name":"ai_write","value":{"res":"14.122.85","payload":{"value":1}}}}`
  Ayrıca `persist.app.camera_ai_figure_active` **ve** `..._figure_trace` açık olmalıdır.
- **Saat:** kameranın `ai` programı, saat 2020'den önceyse dönmeyi reddeder. `sys.timing_done=true` olmadan kişi olaylarını da atar.
  Bunları normalde bulut ayarlar; internetsizken köprü yapar.
- **Kişi olayları** yalnızca `ha_master` programına gönderilir, başka program göremez. Bu yüzden "kişi algılandı" algılayıcısı yoktur.
- **Hareket olayları** `/tmp/mdlog.txt` dosyasına `"av_detected"` ve `"type":"motion"` olarak düşer, **kart olmasa da**. Hareket sürdükçe
  yaklaşık 15 saniyede bir yinelenir. Köprünün `Motion` algılayıcısı bunu okur.

### Görüntü ayarları: `/tmp/vidicond.socket`
`{"cmd":"commissioning","data":{"type":"isp","setting":{"ir_cut":N}}}`

| Alan | Değerler |
|---|---|
| `ir_cut` | 0 kapalı, 1 açık, 2 otomatik (gece görüşü) |
| `flip` ve `mirror` | ikisi 1 = 180° dönük, ikisi 0 = normal; canlı |
| `ldc` | 0/1 lens düzeltme |
| `osd` | 0/1 ekrandaki saat |
| `osd_format` | **strftime metni**, örneğin `"%Y-%m-%d %H:%M:%S"`; yaklaşık 19 karakterden sonrası kesilir |
| `pwrfreq` | 0..2 titreme önleme; gündüz gözle görülür fark yok |

`asetprop` ile değiştirilen bazı ayarlar çalışırken etki etmez, çünkü `ha_master` yalnızca belleğindeki kopyayı gönderir. Bu yüzden
ayar hem `vidicond`'a gönderilir hem de sonraki açılış için kaydedilir.

- **Gizlilik:** `persist.app.camera_sleep=true` yayını, takibi ve kaydı durdurur.
- **Durum ışığı:** mavi ışık `gpio45`. Söndürmek için yönü `in`, yakmak için `high` yapılır.
- **Güvenlik duvarı yok:** çekirdekte netfilter ve `iptables` bulunmaz. `ip route add blackhole` çalışır; ağ kısıtlaması buna dayanır.

## Hafıza kartındaki kayıtlar
- Videolar `/mnt/sdcard/record/YYYYAAGG/SSDDss.mp4`. Adlar **UTC** saatiyledir. En çok 1 dakikalık, H.264 2304x1296 + AAC.
- Yazılmakta olan video `<milisaniye>_tmp.mp4` adını taşır.
- `data.db`, 8 baytlık kayıtlardan oluşur: 4 bayt başlangıç zamanı, 1 bayt süre, 2 bayt sıfır, 1 bayt tür (**0 = video, 1 = hareket**).
  Araya başlık ve bozuk veri karışabilir, atlanmalıdır.

## Denenmiş ve sonuç vermemiş yollar
- `mi_keyboard` sürücüsünü kapatmak kamerayı **sürekli yeniden başlatır**.
- Çalışırken `mi_motor` sürücüsünü çıkarıp takmak onu bozar.
- `killall -9 ai` veya ikinci bir `ai` başlatmak yapay zekâ birimini yeniden başlatana kadar kilitler.
- busybox `killall` ve `pidof` kabuk betiklerini bulamaz; `ps | grep` kullanın.
- Hareket modülündeki "gezinme" ayarı (`roaming_trace`) kamerayı döndürmedi; bu yüzden köprünün kendi gezinmesi var.

## Açık konular
- Titreme önleme modlarından hangisinin 50 Hz olduğu.
- Evcil hayvan ve ses takibinin gerçekten takip edip etmediği.
- Durum ışığının diğer renkleri (büyük olasılıkla gpio44/46).
