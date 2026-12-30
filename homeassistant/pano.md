# Pano: canlı görüntü, ok tuşları, ayarlar ve geçmiş

[English](pano.en.md) | **Türkçe**

Her kamera için tek blok: üstte canlı görüntü ve üzerinde ok tuşları, altında açılıp kapanan ayarlar, en altta geçmiş kayıtlar.
Görüntü dönüştürülmeden aktarılır, bu yüzden sunucuyu yormaz. Yalnızca ses dönüştürülür.

## 1. Canlı görüntü
1. **go2rtc** eklentisini kurun. [go2rtc.ornek.yaml](go2rtc.ornek.yaml) dosyasındaki yayınları kendi IP'lerinizle ekleyin ve
   **mutlaka şifre koyun**.
2. [WebRTC Camera](https://github.com/AlexxIT/WebRTC) entegrasyonunu kurun. go2rtc adresi olarak **`http://localhost:1984/`** yazın.

> **Neden localhost?** go2rtc kendi makinesinden gelen bağlantıya şifre sormaz. Ev ağındaki IP'yi yazarsanız kart `401` hatası verir.

## 2. Pano
1. **Ayarlar → Cihazlar ve hizmetler → Yardımcılar** bölümünde `Kamera 1 ayarlari` adında bir **anahtar** oluşturun
   (`input_boolean.kamera_1_ayarlari` olur). Ayarlar bölümünün açık mı kapalı mı olduğunu tutar.
2. **Ayarlar → Panolar** bölümünden yeni pano oluşturun, **ham yapılandırma düzenleyicisini** açın.
3. [pano_kamera_bolumu.yaml](pano_kamera_bolumu.yaml) içeriğini `views:` altına bir liste öğesi olarak yapıştırın.
4. Geçmiş kartındaki `aqara_e1_xxxx` yerine kendi kameranızınkini yazın ya da `camera:` satırını silin; o zaman kamera seçme
   listesi çıkar. Kart, [geçmiş kayıtlar eklentisini](../docs/gecmis-kayitlar.md) kurunca çalışır.

## 3. Birden fazla kamera
`mqtt.conf` içinde her kameraya ayrı `NAME` verin. Varlık adları buradan türer: `Aqara Camera E1 2` adı
`switch.aqara_camera_e1_2_image_flip` olur. Sonra panodaki `- type: grid` bölümünü kopyalayın; başlığı, yayın adını, yardımcı
anahtarı ve varlık adlarının önekini değiştirin.

## 4. Kime hangi kamera?
Home Assistant bir panoyu yalnızca yöneticilere gösterebilir, tek bir kullanıcıya özel gizleyemez. İki pano bunu çözer:

| Pano | "Yalnızca yönetici" | İçindekiler |
|---|---|---|
| Tüm Kameralar | açık | bütün kameralar, ayarlar ve geçmişle |
| Kameralar | kapalı | herkesin görebileceği kameralar, ayarsız |

Bu yalnızca **ekranda gizler**, gerçek bir yetki sistemi değildir; varlıklar başka ekranlarda görünebilir. Yayınların doğrudan
açılmaması için go2rtc'ye şifre koyun ve [Ev ağına kapatma](../README.md#ev-ağına-kapatma) özelliğini açın.
