# Aqara Camera E1'in dizginleri artık sizde

[English](README.en.md) | **Türkçe**

Aqara Camera E1 iyi bir kamera, ama patronu bulut. Bu proje kamerayı **Home Assistant'a bağlar ve bulutu isteğe bağlı hâle
getirir**: döndürün, takip ettirin, geçmişini izleyin, hareketinde ışık yakın. Hepsi evinizin içinde, lehim yapmadan.

> **Bu proje, Fabian Knaack'ın [faabsen/aqara-e1-local](https://github.com/faabsen/aqara-e1-local) projesine dayanır (MIT).**
> Kamerayı açma (root) yöntemi, MQTT köprüsünün ilk hâli, motor ve mesaj yolu araçları onun emeğidir; commit'i bu reponun
> geçmişinde korunmuştur. Lütfen orijinal projeye yıldız verin.

## Neler kazanıyorsunuz?

### 🎞️ Geçmiş, Home Assistant'ın içinde
Aqara uygulamasındaki zaman çizgisinin aynısı: kayıtlar açık mavi, **hareketler koyu mavi**. Dokunun, o andan izleyin.
- **Kart varsa** kameradaki hafıza kartından okur. Kartı sökmek yok, kopyalamak yok.
- **Kart yoksa** kamerayı ağdaki bir diske (SMB) kaydeder. Modeme takılı eski bir USB disk bile yeter.
- **Kendisi karar verir.** Kart bozulursa diske geçer, kart takılınca geri döner. Kameralar kendiliğinden bulunur.
- Görüntüyü yeniden sıkıştırmaz, sunucuyu yormaz. Eski kayıtları kendisi siler.

→ [Geçmiş kayıtlar nasıl kurulur?](docs/gecmis-kayitlar.md)

### 🕹️ Tam kumanda
- Canlı görüntünün üzerinde ok tuşları, dört kayıtlı konum, açı kaydırıcıları, tek tuşla kalibrasyon.
- **Görüntüyü çevirme:** tavana asılı kamera için 180° dönüş, yayın kesilmeden. Oklar da görüntüyle birlikte döner.
- **Otomatik gezinme:** kamera konumları sırayla dolaşır; siz dokununca kumandayı bırakır.
- Gizlilik modu, gece görüşü, lens düzeltme, ekrandaki saat, durum ışığı.

### 🚶 Hareket ve takip
- **Hareket algılayıcı:** bildirim ve otomasyon için hazır. HomeKit eşleştirmesi ve hafıza kartı gerekmez.
- **Kişi takibi** internetsiz çalışır. Evcil hayvan ve ses takibi ayrı anahtarlardır.

### 🔒 Ev ağına kapatma
Kameranın görüntü şifresi internette yazıyor (`admin/123456`). Tek anahtarla kameraya **yalnızca Home Assistant ve modem**
ulaşabilir. Aqara uygulaması yine çalışır. Modem yeniden başlasa da kural kendini onarır.

### 📷 Kaç kamera olursa olsun
Tek betik, tek eklenti. Her kameraya bir ad verin, gerisini Home Assistant bulur. Dört kamerada denendi.

## Nereden başlamalı?
| Ne istiyorsunuz? | Sayfa |
|---|---|
| Sıfırdan kurmak | **[Baştan sona kurulum](docs/kurulum.md)** |
| Home Assistant tarafını ayarlamak | [Home Assistant ayarları](homeassistant/kurulum.md) |
| Canlı görüntülü pano yapmak | [Pano](homeassistant/pano.md) |
| Geçmişi izlemek, SMB diske kaydetmek | [Geçmiş kayıtlar](docs/gecmis-kayitlar.md) |
| Kendi özelliğinizi eklemek | [Geliştirme rehberi](docs/gelistirme.md) |
| Bunların nasıl yapıldığını okumak | [Neler yaptık, nasıl yaptık?](docs/neler-yaptik.md) |
| Teknik derinlik | [Donanım notları](docs/donanim-notlari.md) |

## Başlamadan bilin
> ⚠️ Kurulum kameranın sistemini değiştirir. Cihaz kullanılamaz hâle gelebilir ve **garantisi biter**. Önce tam yedek alın;
> `FAC` bölümü (Wi-Fi ayar verisi) her cihaza özeldir, kaybolursa geri getirilemez.

- Yalnızca **CH-C01E** modeli ve **4.5.20_0020** yazılımıyla denendi.
- **Lehim gerekmez.** Kameranın kendi SD kart kurtarma modu kullanılır.
- Aqara uygulamasından yazılım güncellemesi yapmayın; bu kurulumla denenmedi.
- Bu repoda Aqara'nın hiçbir dosyası yoktur. Betik onları herkese açık kaynaklardan indirir ve doğrular (aşağıda).

## Kısaca kurulum
1. Yazılımı indirin, değiştirilmiş sistemi hazırlayın, SD kartla **iki kez** yazın.
2. Yedek alın.
3. Mosquitto'da kullanıcı açın, `camera/mqtt.conf` dosyasını doldurun.
4. `./build_tools.sh` ile araçları derleyin, tek komutla kameraya kurun.
5. Home Assistant'ta panoyu ve geçmiş kayıtları ekleyin.

Komutların tamamı ve olası sorunlar: **[docs/kurulum.md](docs/kurulum.md)**.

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
| Motion | binary_sensor | Hareket algılayıcı. Kart veya HomeKit eşleştirmesi gerekmez. Kamera kendi dönerken de açılır |
| Moving | binary_sensor | Köprü kamerayı hareket ettirirken (+12 sn) açıktır; kameranın kendi hareketini hareket algılamadan ayırmak için kullanılır |
| Telnet | switch | 23 portunda root erişimi; broker'a yaklaşık 10 dakika ulaşılamazsa kendiliğinden yeniden açılır |

## Nasıl çalışır?
Kameranın kendi programlarına dokunulmaz, yanlarına küçük bir **köprü** konur:
```
 Home Assistant ◄──MQTT──► ptz_bridge.sh (kamerada)
                              ├─ motorctl3 ──► motor                    (yatay/dikey hareket)
                              ├─ aibus ──────► kameranın iç mesaj yolu  (takip, gece görüşü, çevirme, lens, saat)
                              ├─ asetprop ───► kameranın ayarları       (gizlilik, kişi algılama)
                              ├─ günlük ─────► hareket algılayıcı
                              └─ recserve ───► hafıza kartı, salt okunur (geçmiş kayıtlar)

 Geçmiş kartı ◄── aqara_e1_history ◄──┬── kart varsa: recserve
                  (Home Assistant)     └── kart yoksa: canlı yayın ──► ağ diski (SMB)
```
Köprü, kameranın yazılabilir `/data` bölümünde durur ve açılışta kendisi başlar. İnternet yokken saati de o ayarlar; çünkü kameranın
yapay zekâsı saati bilmeden dönmez.

## Dosyalar
| Yol | Ne işe yarar |
|---|---|
| `camera/ptz_bridge.sh` | Home Assistant ile kamera arasındaki köprü |
| `camera/install_ptz.sh` | kurulum ve güncelleme betiği, kamerada çalışır |
| `camera/post_init.sh` | açılışta köprüyü başlatır |
| `camera/mqtt.conf.example` | ayar dosyası örneği |
| `custom_components/aqara_e1_history/` | geçmiş kayıtlar: Home Assistant eklentisi ve zaman çizgisi kartı |
| `homeassistant/` | pano, go2rtc ve otomasyon örnekleri |
| `src/` | kamerada çalışan C araçları: motor, mesaj yolu, kayıt okuyucu |
| `build_tools.sh` | C araçlarını kamera için derler |
| `rootfs-mod/`, `scripts/` | sistemi hazırlama, indirme, yedekleme, eski deneme betikleri |
| `recon/` | kamera açılmadan önce kullanılan ağ taramaları |

Kodun içindeki teknik açıklamalar, orijinal projeyle uyumlu kalsın diye çoğunlukla İngilizcedir. Kullanıcının okuması gereken her şey
Türkçedir; varlık adları Home Assistant'ta İngilizce görünür, isterseniz oradan değiştirebilirsiniz.

## İndirilen dosyalar
| Dosya | Ne işe yarar | Kaynak | MD5 |
|---|---|---|---|
| orijinal OTA `4.5.20_0020` | değiştirilmiş sürümün üretildiği `rootfs.bin` bunun içindedir | [absent42/Aqara-Firmware-Archive](https://github.com/absent42/Aqara-Firmware-Archive) (GitHub, hesap gerekmez) | `a22216a432d80e2b0b5b89872be1e088` |
| yapay zekâ modeli `3.6.0` | internetsiz otomatik takibi geri getirir (`/res/encModels`) | Aqara'nın herkese açık sunucusu (`cdn.aqara.com`; kameranın yapay zekâ güncellemesinde günlüğe yazdığı adres) | `64d553fd06fc794feb6d7b151efb9b84` |

İkisi de hesap istemeden iner. Yapay zekâ modeli yalnızca kişi takibi çalışmıyorsa gerekir.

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

## Kapatma ve geri dönme
- Köprüyü durdurmak: kamerada `touch /data/ptz/DISABLED` ve yeniden başlatma.
- Orijinal açılışa dönmek: `rm /data/scripts/post_init.sh` ve yeniden başlatma.
- Kamera açılmıyorsa: orijinal `rootfs.bin` dosyasını SD kartla iki kez yazın.

## Güvenlik hatırlatması
`mqtt.conf` ve flash yedekleri şifre içerir. İkisi de git'e eklenmez; paylaşmayın ve dışarıdaki bir kameranın kartında yedek bırakmayın.

## Sorumluluk reddi
Bağımsız bir araştırma projesidir, Aqara/Lumi ile bağlantısı yoktur. Kullanım riski size aittir.

## Lisans
[MIT](LICENSE). Yalnızca bu repodaki kod ve belgeler için geçerlidir; Aqara firmware'i dâhil değildir.
Orijinal çalışma © 2026 Fabian Knaack, değişiklikler © 2026 osmanmahmutcepoglu.
