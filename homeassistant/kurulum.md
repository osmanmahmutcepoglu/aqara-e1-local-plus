# Home Assistant ayarları

[English](kurulum.en.md) | **Türkçe**

Kameraya köprüyü kurmadan önce 1. adımı, kurduktan sonra diğerlerini yapın. Kamera tarafı: [docs/kurulum.md](../docs/kurulum.md).

## 1. Mosquitto (MQTT sunucusu)
Kamera ile Home Assistant bu sunucu üzerinden konuşur.

1. **Ayarlar → Eklentiler** (yeni sürümlerde **Uygulamalar**) bölümünden **Mosquitto broker**'ı kurup başlatın.
2. Eklentinin yapılandırmasında kamera için ayrı bir giriş açın, örneğin kullanıcı adı `aqara-e1`.
3. Home Assistant **MQTT** entegrasyonunu önerir, kabul edin.
4. Kullanıcı adını ve şifreyi `camera/mqtt.conf` dosyasına yazın.

Köprü çalışınca **Aqara Camera E1** cihazı MQTT entegrasyonunun altında kendiliğinden belirir. Elle varlık eklemezsiniz.

## 2. Görüntü
İki yol var:

- **Önerilen:** go2rtc ile düşük gecikmeli görüntü ve üzerinde ok tuşları. Anlatımı: [pano.md](pano.md).
- **Basit:** *Generic Camera* entegrasyonunu `rtsp://admin:123456@<KAMERA_IP>:8554/ch1` adresiyle ekleyin.

`admin/123456` girişi yalnızca kamerada `persist.app.debug_log=true` iken vardır. Kurulum betiği bunu ayarlar; kapalıyken kamera
her açılışta rastgele bir şifre üretir.

## 3. Geçmiş kayıtlar
Hafıza kartındaki kayıtları izlemek, kartsız kamerayı ağ diskine kaydetmek için: [docs/gecmis-kayitlar.md](../docs/gecmis-kayitlar.md).

## 4. Hareket bildirimi (isteğe bağlı)
Köprü her kameraya bir **Motion** algılayıcısı ekler. Örnek otomasyon:

```yaml
alias: "Kapıda hareket var"
triggers:
  - trigger: state
    entity_id: binary_sensor.aqara_camera_e1_motion
    to: "on"
conditions:
  - condition: state                       # kamerayı siz çevirdiyseniz bildirim gelmesin
    entity_id: binary_sensor.aqara_camera_e1_moving
    state: "off"
actions:
  - action: notify.notify
    data:
      message: "Kapı kamerası hareket algıladı."
```

## 5. Gizlilikte ışığı söndürme (isteğe bağlı)
[otomasyon_gizlilikte_isik_kapali.yaml](otomasyon_gizlilikte_isik_kapali.yaml) dosyasındaki otomasyonu ekleyin.

## 6. Apple Ev (isteğe bağlı)
*HomeKit Bridge* entegrasyonunu RTSP kamerası için **aksesuar** kipinde kurun: `video_codec: copy`, `support_audio: true`,
`camera_mode: secure_video`, `linked_motion_sensor:` için [hareket aynası](hareket-aynasi.md). Ok tuşları ve gizlilik anahtarı
normal bir HomeKit Bridge ile ayrı düğmeler olarak aktarılabilir; Apple Ev'in kamera ekranında yön tuşu yoktur.
Bu bölüm orijinal projeden gelir, bu sürümde ayrıca denenmedi.
