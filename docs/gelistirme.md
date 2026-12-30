# Kendi özelliğinizi ekleyin

Kameraya nasıl yeni bir düğme, anahtar veya algılayıcı eklenir? Bu sayfa, bu projedeki özellikleri eklerken izlenen yolu anlatır.
Temel düzeyde Linux komutu bilmek yeterlidir.

## Önce büyük resim
```
Home Assistant ──MQTT──► ptz_bridge.sh ──► motorctl3 / aibus / asetprop ──► kameranın kendi programları
               ◄──MQTT──
```
Kameranın kendi programlarına **dokunmuyoruz**. Yanlarına bir köprü koyuyoruz. Köprü Home Assistant'tan komut alır, kameranın
anlayacağı dile çevirir ve sonucu geri bildirir. Yaptığınız hata bu yüzden çoğunlukla kamerayı değil, yalnızca köprüyü durdurur.

| Dosya | Görevi |
|---|---|
| `camera/ptz_bridge.sh` | bütün özelliklerin toplandığı betik; çoğu iş yalnızca burada biter |
| `src/*.c` | kabuk betiğinin yapamadığı işler: motor, soketler, kayıt okuyucu |
| `custom_components/aqara_e1_history/` | Home Assistant'taki geçmiş kayıtlar |

## Köprünün dört parçası
Her özellik aynı dört parçadan oluşur. Durum ışığını örnek alalım:

| Parça | Köprüdeki karşılığı |
|---|---|
| 1. Durumu oku | `led_state` → `ON` veya `OFF` yazar |
| 2. Değiştir | `set_led ON` → işi yapar, kalıcı ayarı kaydeder, yeni durumu bildirir |
| 3. Home Assistant'a tanıt | `discovery` içinde bir `pub homeassistant/switch/...` satırı |
| 4. Komutu yakala | `handle` içinde `*/led/set) set_led "$p" ;;` |

`B` değişkeni kameranın MQTT adresidir (`aqara_e1/xxxx`). `pub konu değer` ise bir değeri Home Assistant'a gönderir.

## Örnek 1: Algılayıcı ekleme (çalışma süresi)
En kolay başlangıç budur; kamerada hiçbir şeyi değiştirmez.

**Tanıt.** `discovery` içinde, `moving` satırının yanına:
```sh
  pub homeassistant/sensor/$UID_/uptime/config '{"name":"Uptime","uniq_id":"'$UID_'_uptime","stat_t":"'$B'/uptime/state","unit_of_meas":"h","ent_cat":"diagnostic",'"$dev"'}'
```
**Bildir.** Dakikada bir çalışan bölümde, `rec_apply;` sözcüğünden sonra:
```sh
read -r up x </proc/uptime; pub $B/uptime/state $(( ${up%.*} / 3600 ));
```
Köprüyü yeniden başlatınca kameranın altında yeni bir algılayıcı belirir. Home Assistant'ta hiçbir ayar yapmazsınız.

## Örnek 2: Anahtar ekleme
Kalıp şudur; `ozellik` yerine kendi adınızı yazın:
```sh
# oku ve değiştir
ozellik_state(){ case "$(agetprop persist.app.AYAR_ADI)" in true|1) echo ON;; *) echo OFF;; esac; }
set_ozellik(){ case "$1" in ON) v=true;; OFF) v=false;; *) return;; esac      # beklenmeyen değeri yok say
  asetprop persist.app.AYAR_ADI $v; sync; pub $B/ozellik/state "$(ozellik_state)"; log "ozellik $1"; }

# discovery içine
  pub homeassistant/switch/$UID_/ozellik/config '{"name":"Ozellik","uniq_id":"'$UID_'_ozellik","cmd_t":"'$B'/ozellik/set","stat_t":"'$B'/ozellik/state",'"$dev"'}'
  pub $B/ozellik/state "$(ozellik_state)"

# handle içine
    */ozellik/set) set_ozellik "$p" ;;
```
**Durumu yazdığınız değerden değil, kameradan geri okuyun.** Home Assistant böylece isteneni değil, gerçekten olanı gösterir.

## Kameranın ayarlarını keşfetme
Kamerada Telnet ile:
```sh
agetprop | grep camera                                  # bütün kamera ayarları ve değerleri
tail -f /tmp/mdlog.txt                                  # görüntü, kayıt ve yapay zekâ programlarının günlüğü
tail -f /tmp/bmlog.txt                                  # ana programın günlüğü
```
En verimli yöntem: günlüğü açık bırakın, **Aqara uygulamasında bir ayarı değiştirin** ve günlükte ne geçtiğine bakın. Uygulamanın
gönderdiği mesajı köprüden de gönderebilirsiniz. Örneğin gece görüşünü açmak:
```sh
/data/ptz/aibus /tmp/vidicond.socket -w 1 '{"cmd":"commissioning","data":{"type":"isp","setting":{"ir_cut":1}}}'
```
Hareket algılayıcı da böyle bulundu: günlük izlenirken kamera döndürüldü ve `"av_detected"` satırı yakalandı. Bilinen mesajların
listesi: [donanim-notlari.md](donanim-notlari.md).

## Güvenli deneme sırası
1. **Bilgisayarda söz dizimini denetleyin:** `sh -n camera/ptz_bridge.sh`
2. **Aynı kabukla deneyin.** Kamerada busybox vardır, bash değil. Bir parçayı bilgisayarda aynı ortamda çalıştırabilirsiniz:
   ```sh
   podman run --rm -it -v "$PWD":/w docker.io/library/busybox:1.31.1 sh
   ```
3. **Telnet'i açık tutun**, *Ev ağına kapat*'ı kapatın. Hata yaparsanız geri dönüş yolunuz budur.
4. **Tek kamerada** kurun: [kurulum](kurulum.md#6-araçları-derleyin-ve-kurun) komutu eski köprüyü `.bak` olarak saklar.
5. **Günlüğe bakın:** `cat /tmp/ptz_bridge.log`
6. **Yeniden başlatıp bir daha bakın.** Çalışırken düzgün olan bir ayar açılışta kaybolabilir.
7. Ancak bundan sonra diğer kameralara geçin.

Geri dönmek için:
```sh
cd /data/ptz && cp ptz_bridge.sh.bak ptz_bridge.sh && reboot
```

## C ile yazılmış araç ekleme
Kaynağı `src/` klasörüne koyun, adını `build_tools.sh` içindeki `for t in ...` satırına ve `camera/install_ptz.sh` içindeki üç
listeye ekleyin. Kamerada kütüphane aramamak için statik derlenir. Çıktı 32 bit ARMv7'dir, bilgisayarda çalışmaz.

`src/recserve.c` iyi bir örnektir: yalnızca okur, tek adrese yanıt verir, düşük önceliklidir ve hızını sınırlar. Kameraya sürekli
çalışan bir şey ekleyecekseniz siz de aynısını yapın.

## Altın kurallar
- `killall -9 ai` **kullanmayın**; yapay zekâ birimi yeniden başlatana kadar kilitlenir.
- Kameranın kendi programlarını değiştirmeyin, durdurmayın. Yanlarına ekleyin.
- `/data` bölümü flash bellektir. Sık değişen veriyi oraya değil `/tmp` içine yazın.
- Sonsuz döngüye mutlaka `sleep` koyun; işlemci zayıftır.
- Uzaktan erişimi kesebilecek bir özellik yazıyorsanız **kendini geri alma yolunu da** yazın. Köprü bu yüzden MQTT sunucusuna
  10 dakika ulaşamayınca Telnet'i kendisi açar.
- Şifre, IP ve MAC adreslerini günlüğe, ekran görüntüsüne ve git'e koymayın.

## Katkı
Yeni bir özellik eklediyseniz *pull request* açın. Hangi kamera modelinde ve yazılım sürümünde denediğinizi, neyi **denemediğinizi**
yazmanız yeterli.
