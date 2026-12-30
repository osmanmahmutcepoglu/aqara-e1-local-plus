# Baştan sona kurulum

Hiç root'lanmamış bir Aqara Camera E1'i Home Assistant'tan yönetilir hâle getirir. Lehim gerekmez. Sırayla gidin, adım atlamayın.

> ⚠️ **Başlamadan okuyun.** Bu işlem kameranın yazılımını değiştirir; garantiyi bitirir ve yanlış giderse kamerayı bozabilir.
> Yalnızca **CH-C01E** modelinde ve **4.5.20_0020** sürümünde denendi. Yalnızca kendi kameranızda yapın.

## Gerekenler
- Aqara Camera E1; Aqara uygulamasına eklenmiş ve **Wi-Fi'ye bağlı**
- FAT32 biçimli bir microSD kart (içindekiler silinebilir olmalı)
- Linux bilgisayar. Windows'ta **WSL** yeterli (`wsl --install`)
- Home Assistant ve [Mosquitto](../homeassistant/kurulum.md)
- Modemde sabitlenmiş iki IP: biri Home Assistant'a, biri kameraya

Gerekli programlar (Debian/Ubuntu/WSL):
```sh
sudo apt install git curl squashfs-tools python3 podman telnet
git clone https://github.com/osmanmahmutcepoglu/aqara-e1-local-plus.git
cd aqara-e1-local-plus
```

## 1. Orijinal yazılımı indirin
```sh
./scripts/fetch_blobs.sh
```
Dosyalar `blobs/` klasörüne iner ve sağlamaları (MD5) doğrulanır. "MD5 MISMATCH" görürseniz devam etmeyin.

## 2. Değiştirilmiş sistemi hazırlayın
```sh
tail -c +105 blobs/firmware_4.5.20_0020.bin | tar xv rootfs.bin
sudo rootfs-mod/build_mod_rootfs.sh rootfs.bin rootfs.bin.mod
```
İlk komut 104 baytlık Aqara başlığını atlayıp sistemi çıkarır. İkincisi Telnet ile yönetici girişini ekler ve
motor sürücüsünün açılışta düzgün yüklenmesini sağlar.

## 3. Kameraya yazın
1. `rootfs.bin.mod` dosyasını SD karta **`rootfs.bin`** adıyla kopyalayın. Kartta başka `.bin` dosyası olmasın.
2. Kameranın fişini çekin, kartı takın.
3. **Reset düğmesini basılı tutarken** fişi takın. Yazma bitip kamera yeniden açılana kadar **gücü kesmeyin**.
4. **Aynı işlemi bir kez daha yapın.** Kamerada iki sistem bölümü vardır; her yazma birini değiştirir.
5. Kartı çıkarın ve `rootfs.bin` dosyasını silin.

## 4. Yedek alın (atlamayın)
Kamerada her cihaza özel Wi-Fi ayar verisi (`FAC` bölümü) vardır; kaybolursa geri getirilemez. `scripts/mtd_backup.sh` dosyasını
karta koyun, kartı takın ve bağlanın:
```sh
telnet <KAMERA_IP>
sh /mnt/sdcard/mtd_backup.sh
```
Biten yedeği karttan bilgisayara kopyalayın, sonra karttan silin. İçinde Wi-Fi şifreniz vardır.

## 5. Ayar dosyasını doldurun
```sh
cp camera/mqtt.conf.example camera/mqtt.conf
nano camera/mqtt.conf
```
`HOST` (Home Assistant'ın IP'si), `USER` ve `PASS` yeterlidir. Birden fazla kamerada her kurulumdan önce `NAME` satırını değiştirin.

## 6. Araçları derleyin ve kurun
Bilgisayarda, reponun ana klasöründe:
```sh
./build_tools.sh
python3 -m http.server 8000
```
Bu pencere açık kalsın. Başka bir pencereden kameraya bağlanıp kurun:
```sh
telnet <KAMERA_IP>
wget -O /tmp/i.sh http://<BILGISAYAR_IP>:8000/camera/install_ptz.sh && sh /tmp/i.sh <BILGISAYAR_IP> autostart
```
- "debug_log acildi" yazarsa kamerayı bir kez yeniden başlatın.
- Bitince ilk penceredeki sunucuyu `Ctrl+C` ile **kapatın**; açıkken `mqtt.conf` içindeki şifre ağdan okunabilir.
- **WSL kullananlar:** WSL varsayılan ağ kipinde dışarıdan görünmez. 8000 sunucusunu Windows'ta, aynı klasörde
  `py -m http.server 8000` ile çalıştırın ya da WSL'i *mirrored* ağ kipine alın. Windows Güvenlik Duvarı izin sorarsa yalnızca özel
  ağ için onaylayın.

## 7. Kontrol edin
Home Assistant'ta **Ayarlar → Cihazlar ve hizmetler → MQTT** altında **Aqara Camera E1** görünmeli. *Pan/tilt left* düğmesine basın,
kamera dönmeli. Dönüyorsa kurulum tamamdır.

Sırada: [canlı görüntü ve pano](../homeassistant/pano.md) → [geçmiş kayıtlar](gecmis-kayitlar.md).

## 8. Güvenliği sıkılaştırın
1. Home Assistant'ta **Telnet** anahtarını kapatın.
2. **Block LAN access** (Ev ağına kapat) anahtarını açın.
3. Aqara uygulamasını yedek olarak istemiyorsanız kameranın internetini modemden kesin. Uygulamayı kullanacaksanız kesmeyin.

## Kişi takibi çalışmıyorsa
İnternetsiz takip için yapay zekâ modeli 3.6.0 gerekir. 6. adımdaki sunucu açıkken kamerada:
```sh
wget -O /tmp/lumi_fw_ai.bin http://<BILGISAYAR_IP>:8000/blobs/model_3.6.0.bin && ai_upgrade.sh
```

## Güncelleme
`git pull`, `./build_tools.sh`, sonra 6. adımdaki kurulum komutu. Öncesinde Home Assistant'tan **Ev ağına kapat**'ı kapatıp
**Telnet**'i açın, bitince eski hâline getirin. Eski köprü `/data/ptz/ptz_bridge.sh.bak` olarak kalır.

## Sorun çıkarsa
| Belirti | Çözüm |
|---|---|
| Telnet bağlanmıyor | *Ev ağına kapat* açık mı, *Telnet* kapalı mı, bakın. Kamera MQTT sunucusuna yaklaşık 10 dakika ulaşamazsa Telnet'i kendisi açar; *Ev ağına kapat* açıksa yine yalnızca `HOST` adresinden bağlanılır |
| Cihaz Home Assistant'ta çıkmıyor | Kamerada `cat /tmp/ptz_bridge.log` çalıştırın. Çoğu zaman `mqtt.conf` içindeki IP veya şifre yanlıştır |
| Görüntü yok, kontrol var | Kameranın IP'si değişmiş olabilir. go2rtc ayarındaki adresi düzeltin, modemde IP'yi sabitleyin |
| Köprüyü geçici durdurmak | `touch /data/ptz/DISABLED` ve yeniden başlatma |
| Orijinal açılışa dönmek | `rm /data/scripts/post_init.sh` ve yeniden başlatma |
| Kamera sürekli yeniden başlıyor | 3. adımı **orijinal** `rootfs.bin` ile iki kez yapın. SD kurtarma bu durumda da çalışır |
