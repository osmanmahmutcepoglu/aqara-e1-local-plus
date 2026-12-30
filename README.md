# Aqara Camera E1 — Home Assistant'ta yerel kontrol, genişletilmiş sürüm

[English](README.en.md) | **Türkçe**

> **Bu proje, Fabian Knaack'ın [faabsen/aqara-e1-local](https://github.com/faabsen/aqara-e1-local) projesine dayanır (MIT).**
> Root yöntemi, MQTT köprüsü, motor ve mesaj yolu araçları ile tersine mühendislik o projenin emeğidir; commit'i bu reponun
> geçmişinde korunmuştur. Bu repo aşağıdaki özellikleri ekler. Lütfen orijinal projeye yıldız verin.

## Bu sürümün ekledikleri
- **Görüntüyü çevirme** — görüntüyü yeniden başlatmadan, canlı olarak 180° döndürür. Ok düğmeleri de görüntüye uyar.
- **Otomatik gezinme (patrol)** — kayıtlı konumları dolaşır (yoksa sağa sola tarar). Elle yapılan her hareket gezinmeyi durdurur.
- **Lens düzeltme, ekrandaki saat, titreşim önleme** — canlı, yeniden başlatma gerekmez; açılıştan sonra yeniden uygulanır.
- **Evcil hayvan takibi ve ses takibi** — kişi takibinden ayrı anahtarlar.
- **Ev ağına kapatma (Block LAN access)** — kameraya yalnızca Home Assistant ve modem/router ulaşabilir; Aqara uygulaması çalışmaya devam eder.
- **Birden fazla kamera** — hepsi için tek betik, her kameraya ayrı ad (`mqtt.conf` içinde `NAME`).
- **İnternetsiz saat** — Home Assistant 80 portundayken de çalışır; saat dilimi kameradan alınır.
- **Pano, go2rtc ve erişim notları** (İngilizce): [homeassistant/dashboard.md](homeassistant/dashboard.md).

**Aqara Camera E1**'i (CH-C01E / `lumi.camera.acn006`, SigmaStar Infinity6E, firmware 4.5.20_0020) root'layın ve her şeyi
MQTT üzerinden Home Assistant'tan yönetin: **yatay/dikey hareket, otomatik takip, gizlilik, gece görüşü, LED, kayıtlı konumlar**.
Bunların hepsi kameranın internet erişimi kapalıyken çalışır. Görüntü HA'ya yerel RTSP ile gelir ve HomeKit Secure Video ile
Apple Ev'e aktarılabilir.

> ⚠️ Root işlemi, kameranın kendi rootfs'inin üzerine değiştirilmiş bir rootfs yazar. Cihaz kullanılamaz hâle gelebilir ve
> **garantisi biter**. **Önce tam bir flash yedeği alın** (`scripts/mtd_backup.sh`): `FAC` bölümü (Wi-Fi MAC adresi + RF
> kalibrasyonu) her cihaza özeldir, kaybolursa yeniden oluşturulamaz.
>
> **Yazma işlemi için lehim gerekmez.** Kurulum, kameranın kendi **SD kart kurtarma modunu** kullanır (güç verirken reset
> düğmesi basılı tutulur). UART pinlerine bağlanan 3,3 V USB-seri dönüştürücü *isteğe bağlıdır*; yalnızca yazma işlemi ters
> giderse kurtarma ve hata ayıklama için işe yarar.
>
> **Bu repoda Aqara firmware'i yoktur.** `scripts/fetch_blobs.sh` onu herkese açık kaynaklardan indirir ve MD5 ile doğrular
> (bkz. [Firmware ve yapay zekâ modeli](#firmware-ve-yapay-zekâ-modeli)).

## Home Assistant'ta neler gelir
MQTT ile otomatik bulunan **"Aqara Camera E1"** cihazı. Varlık adları HA'da İngilizce görünür:

| Varlık | Tür | Açıklama |
|---|---|---|
| Pan / Tilt | number | Yatay / dikey açı, mutlak derece (yatay −170..170, dikey −15..52) |
| Up / Down / Left / Right | button | Yukarı / aşağı / sol / sağ, 15° adım |
| Recalibrate | button | Motorları yeniden kalibre eder |
| Image flip | switch | Görüntüyü 180° çevirir, canlı. Kalıcı değildir: kamera yeniden başlayınca Aqara uygulamasındaki yön geri gelir |
| Patrol | switch | Otomatik gezinme: kayıtlı konumlar (en az 2) veya yatayda −60/0/60; her durakta `PATROL` saniye bekler, yeniden başlatınca kapanır |
| Auto tracking | switch | Kameranın kendi kişi takibi, internetsiz çalışır |
| Pet tracking / Sound tracking | switch | Evcil hayvan / ses takibi. Kameranın kendi ayarlarını değiştirir; **gerçekten takip ettiği henüz doğrulanmadı** |
| Person detection | switch | Kişi algılama. Kapatılırsa takip de kapanır |
| Privacy mode | switch | Gizlilik modu: yayını ve yapay zekâyı durdurur, istenirse gizlilik konumuna döner, sonra eski konumuna gelir |
| Privacy position | select | Gizlilik konumu: olduğu yerde / lens aşağıda / kayıtlı konum 1–4 |
| Night vision | select | Gece görüşü: otomatik / açık / kapalı (doğrudan vidicond'a gider, canlı uygulanır) |
| Lens correction | switch | Lens düzeltme, canlı |
| On-screen clock | select | Ekrandaki saat: YYYY-MM-DD / DD.MM.YYYY / kapalı, canlı |
| Anti-flicker | select | Titreşim önleme: mod 0–2 (kameranın kendi değerleri; hangisinin 50 veya 60 Hz olduğu henüz bilinmiyor) |
| Status LED | switch | Durum ışığı |
| Block LAN access | switch | Ev ağına kapatma. Başlangıçta kapalıdır, [aşağıya](#ev-ağına-kapatma) bakın |
| Go to / Save preset 1–4 | button | Kayıtlı konuma git / konumu kaydet; `/data/ptz/presets` içinde tutulur |
| Moving | binary_sensor | Köprü kamerayı hareket ettirirken (+12 sn) açıktır; kameranın kendi hareketini hareket algılamadan ayırmak için kullanılır |
| Telnet | switch | 23 portunda root erişimi; broker'a yaklaşık 10 dakika ulaşılamazsa kendiliğinden yeniden açılır |

## Nasıl çalışır
```
 HA (Mosquitto) ◄──MQTT──► ptz_bridge.sh (kamerada, /data/ptz)
                                ├─ motorctl3 ──ioctl──► /dev/mi_motor        (yatay/dikey hareket)
                                ├─ aibus ──► /tmp/miio_agent.socket           (takibi internetsiz etkinleştirme)
                                ├─ aibus ──► /tmp/vidicond.socket             (gece görüşü, çevirme, lens, saat)
                                ├─ asetprop persist.app.*                     (gizlilik, kişi algılama, takip)
                                └─ gpio45 sysfs                               (durum ışığı)
 Orijinal /etc/init.d/S90app ──► /data/scripts/post_init.sh ──► fw_manager + köprüyü (+ telnetd) başlatır
```
Başlatma betiği yazılabilir `/data` bölümünde durduğu için köprü, orijinal firmware güncellemelerinden sonra da kalır. Köprü saati
kendisi ayarlar (isteğe bağlı NTP sunucusu veya HA'nın HTTP `Date` başlığı); çünkü kameradaki `ai` programı geçerli bir saat
olmadan hareket etmez ve kişi bildirmez.

Tüm teknik ayrıntılar (ioctl arayüzü, mesajlar, bölüm haritası, sonuç vermeyen denemeler), İngilizce:
**[docs/hardware-reference.md](docs/hardware-reference.md)**.

## Firmware ve yapay zekâ modeli
Burada telifli hiçbir dosya tutulmaz. İki dosya da herkese açıktır; `scripts/fetch_blobs.sh` gerektiğinde `blobs/` klasörüne
indirir ve MD5 ile doğrular (klasör git'e eklenmez):

| Dosya | Ne işe yarar | Kaynak | MD5 |
|---|---|---|---|
| orijinal OTA `4.5.20_0020` | değiştirilmiş sürümün üretildiği `rootfs.bin` bunun içindedir | [absent42/Aqara-Firmware-Archive](https://github.com/absent42/Aqara-Firmware-Archive) (GitHub, hesap gerekmez) | `a22216a432d80e2b0b5b89872be1e088` |
| yapay zekâ modeli `3.6.0` | internetsiz otomatik takibi geri getirir (`/res/encModels`) | Aqara'nın herkese açık sunucusu (`cdn.aqara.com`; kameranın yapay zekâ güncellemesinde günlüğe yazdığı adres) | `64d553fd06fc794feb6d7b151efb9b84` |

İkisi de Aqara hesabı veya anahtarı olmadan iner. Yapay zekâ modeli isteğe bağlıdır: yalnızca kameranın kendi otomatik takibi için
gerekir ve istenirse bir kez Aqara bulutundan da alınabilir (bkz. Notlar). Çalıştırın:
```sh
./scripts/fetch_blobs.sh        # -> blobs/firmware_4.5.20_0020.bin, blobs/model_3.6.0.bin
```

## Repo düzeni
| Yol | Ne işe yarar |
|---|---|
| `camera/ptz_bridge.sh` | HA'nın otomatik bulduğu MQTT ↔ kamera köprüsü (kamerada çalışır) |
| `camera/post_init.sh` | açılış betiği → `/data/scripts/post_init.sh` |
| `camera/install_ptz.sh` | kurulum/güncelleme betiği, kamerada çalıştırılır |
| `camera/mqtt.conf.example` | broker ayarları şablonu |
| `src/motorctl3.c` | `/dev/mi_motor` aracı (init / stop / pos / goto / status) |
| `src/aibus.c` | Lumi unix-socket mesaj yolu istemcisi |
| `src/legacy/` | motor aracının eski sürümleri (başvuru için duruyor) |
| `build_tools.sh` | `src/*` dosyalarını `bin/` içine statik ARMv7 olarak derler (podman/docker) |
| `rootfs-mod/build_mod_rootfs.sh` | orijinal `rootfs.bin`'den `rootfs.bin.mod` üretir (root erişimi, telnet, `/dev/ptmx`) |
| `scripts/fetch_blobs.sh` | orijinal firmware'i ve yapay zekâ modelini `blobs/` içine indirir, MD5 ile doğrular |
| `scripts/mtd_backup.sh` | SD karta tam NAND yedeği (`nanddump`, 13 bölümün tamamı + SHA256SUMS) |
| `scripts/dev/` | tersine mühendislik sırasında kullanılan denemeler ve testler |
| `recon/` | root öncesinde kullanılan ağ taramaları (portlar, RTSP girişi) |
| `homeassistant/` | HA kurulum notları, otomasyon ve şablon yardımcısı |

## Kurulum (kısa anlatım)
1. **Dosyaları indirin**: `./scripts/fetch_blobs.sh` (orijinal firmware + yapay zekâ modeli, MD5 ile doğrulanır).
2. **Değiştirilmiş rootfs'i üretin**: `rootfs.bin`'i OTA dosyasından çıkarın (teknik belgede *Firmware format* bölümü), sonra
   `squashfs-tools` kurulu bir Linux makinesinde veya konteynerde:
   `sudo rootfs-mod/build_mod_rootfs.sh rootfs.bin rootfs.bin.mod`.
3. **SD kartla yazın (lehimsiz)**: üretilen dosyayı FAT32 karta `rootfs.bin` adıyla koyun, reset düğmesini basılı tutarak
   kameraya güç verin. **Bunu iki kez yapın** (A/B bölümleri).
4. **Yedek alın**: telnet ile bağlanın, `scripts/mtd_backup.sh` dosyasını SD karta koyup çalıştırın, yedeği karttan bilgisayara
   kopyalayın.
5. **Broker**: Mosquitto'da bir kullanıcı oluşturun, `cp camera/mqtt.conf.example camera/mqtt.conf` çalıştırıp dosyayı doldurun.
6. **Araçları derleyin**: `./build_tools.sh`.
   Birden fazla kamera varsa her birini kurmadan önce `mqtt.conf` içinde farklı bir `NAME` yazın.
7. **Kurun**: reponun ana klasöründe `python3 -m http.server 8000` çalıştırın, sonra kamerada:
   ```sh
   wget -O /tmp/i.sh http://<HOST_IP>:8000/camera/install_ptz.sh && sh /tmp/i.sh <HOST_IP> autostart
   ```
   `<HOST_IP>`, bu komutu çalıştırdığınız bilgisayarın IP adresidir. Kurulum `debug_log` ayarını açtığını yazarsa kamerayı bir kez
   yeniden başlatın. Kurulum bitince web sunucusunu kapatın; `mqtt.conf` içindeki şifre o sırada ağdan okunabilir.
8. **Kameranın internetini** router'dan **kapatın** (Aqara uygulaması yedek olarak kalsın istiyorsanız bu adımı atlayın). Görüntü,
   HomeKit ve otomasyonlar için `homeassistant/setup.md` dosyasını izleyin (İngilizce).

> **İsteğe bağlı UART bağlantısı:** RX/TX/GND pinlerine bağlanan 3,3 V USB-seri dönüştürücü (115200 8N1, pinlerin yeri teknik
> belgede) U-Boot'u izlemenizi ve bozuk bir yazma işlemini kurtarmanızı sağlar. Normal kurulumda gerekmez; SD kurtarma, sürekli
> yeniden başlayan kamerada bile çalışır.

**Devre dışı bırakma:** `touch /data/ptz/DISABLED` (köprü kapalı) · `rm /data/scripts/post_init.sh` (tamamen orijinal açılış) · UART her zaman çalışır.

## Notlar
- Otomatik takip için `/res/encModels` içinde "algorithm 3.6.0" yapay zekâ paketi gerekir. Ya `fetch_blobs.sh` ile indirip kameraya
  gönderin (`wget` ile `/tmp/lumi_fw_ai.bin` olarak, sonra `ai_upgrade.sh`) ya da kameranın bu paketi Aqara bulutundan bir kez
  almasına izin verip interneti yeniden kapatın.
- RTSP `admin/123456` girişi yalnızca `persist.app.debug_log=true` iken vardır (kurulum betiği ayarlar).
- Aynı anda iki `ai` programı çalıştırmayın ve asla `killall -9 ai` kullanmayın (yeniden başlatana kadar IPU kilitlenir).
- Aqara uygulamasından firmware güncellemesi yapmayın; bu kurulumla denenmedi.
- `mqtt.conf` ve flash yedekleri şifre içerir. İkisi de git'e eklenmez; paylaşmayın ve dışarıya takılı bir kameranın SD kartında yedek
  bırakmayın.
- Firmware 4.5.20_0020 yüklü dört CH-C01E kamerada denendi.

## Ev ağına kapatma
RTSP girişi herkesçe bilinir (`admin/123456`); yani ağınızdaki herkes görüntüyü izleyebilir. Router'lar genellikle aynı ağdaki
cihazların arasındaki trafiği süzemez, kameranın çekirdeğinde de netfilter yoktur. Köprü bu yüzden ağ yollarını (route) kullanır:
broker (`HOST`) ve router ulaşılabilir kalır, `/24` ağının geri kalanı kara deliğe yönlendirilir ve `wlan0` üzerinde IPv6 kapatılır.

- Home Assistant, aynı makinedeki go2rtc ve (internet üzerinden) Aqara uygulaması çalışmaya devam eder.
- Yerel ağdaki diğer her şey yanıtsız kalır; **telnet ile bağlanan bilgisayarınız** ve kameraya doğrudan eşlenmiş iPhone da buna
  dâhildir. Telnet kullanmadan önce anahtarı HA'dan kapatın.
- `HOST`, kameranın `/24` ağında bir IPv4 adresi olmalı ve değişmemelidir. Router'da bu adresi sabitleyin.
- HA artık yoksa ve kameraya ulaşamıyorsanız, bir bilgisayara kısa süreliğine `HOST`'un IP adresini verin.
- Bu, ev ağı için bir erişim kısıtlamasıdır, tam bir güvenlik duvarı değildir. Cihazlar kameraya yine de paket gönderebilir.

## Sorumluluk reddi
Bağımsız bir araştırma projesidir, Aqara/Lumi ile bağlantısı yoktur. Kullanım riski size aittir.

## Lisans
[MIT](LICENSE). Yalnızca bu repodaki kod ve belgeler için geçerlidir; Aqara firmware'i dâhil değildir.
Orijinal çalışma © 2026 Fabian Knaack, değişiklikler © 2026 osmanmahmutcepoglu.
