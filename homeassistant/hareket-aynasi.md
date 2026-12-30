# Apple Ev için hareket aynası

[English](hareket-aynasi.en.md) | **Türkçe**

> Yalnızca kamerayı **Apple Ev'e (HomeKit Secure Video)** aktaracaksanız gerekir. Home Assistant'ta izlemek için gerekmez.

HomeKit, bağlı hareket algılayıcı tetiklenince kayda başlar. Kameranın algılayıcısı, kamera **kendi döndüğünde de** tetiklenir;
yani siz ok tuşuna basınca boş yere kayıt oluşur. Aşağıdaki algılayıcı bunu süzer: köprünün `Moving` (kamera dönüyor) bilgisi
açıkken hareketi yok sayar.

**Ayarlar → Cihazlar ve hizmetler → Yardımcılar → Şablon → İkili sensör** yolundan oluşturun:

| Alan | Değer |
|---|---|
| Ad | Aqara E1 Hareket |
| Cihaz sınıfı | Hareket |
| Cihaz | RTSP kamerasının cihazı (HomeKit Bridge böyle kendisi eşleştirir) |
| Durum | `{{ is_state('binary_sensor.aqara_camera_e1_motion', 'on') and not is_state('binary_sensor.aqara_camera_e1_moving', 'on') }}` |
| Kullanılabilirlik | `{{ has_value('binary_sensor.aqara_camera_e1_motion') }}` |

`binary_sensor.aqara_camera_e1_motion`, köprünün kendi **Motion** algılayıcısıdır; ek eşleştirme gerekmez. Kamerayı *HomeKit
Device* ile eşlediyseniz onun algılayıcısını da (`binary_sensor.camera_e1_XXXX_motion_sensor`) kullanabilirsiniz.
