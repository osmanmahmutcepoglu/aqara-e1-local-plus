# Geçmiş kayıtlar

Aqara uygulamasındaki zaman çizgisinin aynısı, Home Assistant'ın içinde. **Açık mavi** kayıt olan yerler, **koyu mavi** hareket
algılanan yerler. Bir noktaya dokunun, o andan oynasın; oklarla bir hareketten diğerine atlayın.

## Kaynağı kendisi seçer
| Kameranın durumu | Ne olur |
|---|---|
| Hafıza kartı var | Kayıtlar **karttan** izlenir. Home Assistant'a hiçbir şey kopyalanmaz |
| Kart yok veya bozuk | Kamera **ağ diskine** kaydedilir, geçmiş oradan gelir |
| Sonradan kart takıldı / çıkarıldı | Birkaç dakikada kendisi geçiş yapar. İki yerdeki kayıtlar tek çizgide birleşir |
| Ne kart var ne disk | Kayıt durur, kart bunu yazar. Canlı görüntü ve kontroller çalışmaya devam eder. Disk gelince kendisi devam eder |

Kameraları tek tek tanıtmazsınız: her kamera köprü çalışınca **kendini MQTT ile bildirir**. IP'si değişirse yenisini de bildirir.

## 1. Ağ diskini bağlayın (SMB)
Bütün kameralarınızda kart olsa da bir disk bağlamanız iyi olur; kart bozulunca kayıt oraya geçer.

Disk bir NAS'ta, başka bir bilgisayarda ya da **modemin USB girişinde** olabilir. Çekmecedeki eski bir USB disk bu iş için yeter.

1. Diski modeme veya NAS'a takın. **EXT4** ya da **NTFS** biçiminde bir veri bölümü olduğundan emin olun.
2. SMB (Windows paylaşımı) özelliğini açın, bir paylaşım oluşturun, örneğin `kamera`. **Şifreli bir kullanıcı** tanımlayın ve
   anonim erişimi kapatın; yoksa evdeki ağa giren herkes kayıtları izler.
3. Home Assistant'ta **Ayarlar → Sistem → Depolama → Ağ depolaması ekle**:

| Alan | Değer |
|---|---|
| Ad | `kamera` |
| Kullanım | **Medya** |
| Sunucu | modemin veya NAS'ın IP'si |
| Protokol | Samba/Windows (CIFS) |
| Paylaşım, kullanıcı, şifre | 2. adımdakiler |

Bağlanınca diskin yolu **`/media/kamera`** olur.

## 2. Eklentiyi kurun
1. Bu repodaki `custom_components/aqara_e1_history` klasörünü Home Assistant'ın `/config/custom_components/` klasörüne kopyalayın.
2. Home Assistant'ı yeniden başlatın.
3. **Ayarlar → Cihazlar ve hizmetler → Entegrasyon ekle → Aqara E1 History** seçin ve doldurun:

| Alan | Anlamı |
|---|---|
| Kartsız kameralar için klasör | örneğin `/media/kamera` |
| Saklanacak gün | 7 = bir hafta |
| Yalnızca yöneticiler | açıkken diğer kullanıcılar kayıtları göremez |

Bir kez kurulur, bütün kameralar için geçerlidir. Kameranın köprüsünde `recserve` dosyası da kurulu olmalı; bu repodaki kurulum
betiği onu kendisi koyar.

## 3. Panoya kart ekleyin
```yaml
type: custom:aqara-e1-history-card
camera: aqara_e1_xxxx   # isteğe bağlı: Wi-Fi MAC adresinin son 4 karakteri. Yazmazsanız kamera listesi çıkar
title: Geçmiş kayıtlar  # isteğe bağlı
collapsed: true         # isteğe bağlı: kapalı başlasın
```

## Ne kadar yer kaplar?
Kamera başına **günde yaklaşık 13-20 GB**. Gece ve hareketsiz görüntü az, hareketli gündüz görüntüsü çok yer tutar.

| Kartsız kamera | 7 gün |
|---|---|
| 1 | 90-140 GB |
| 2 | 180-280 GB |

Süresi dolan kayıtlar silinir. Diskte 15 GB'tan az yer kalırsa süre beklenmeden **en eski kayıttan** başlanarak yer açılır. Bu yüzden
diskte başka büyük dosyalar tutmayın; onlar yer kapladıkça kamera geçmişi kısalır. Eklenti yalnızca kendi klasöründeki kendi
kayıtlarını siler, başka dosyaya dokunmaz.

## Sunucuyu yorar mı?
Hayır. Görüntü **yeniden sıkıştırılmaz**, kameradan geldiği gibi yazılır. Asıl yük ağ ve disktedir.

Karttan izlemede kamera öncelikli kalır: okuyucu düşük önceliklidir, aynı anda en çok 2 video verir ve hızı sınırlıdır. Ölçümde iki
video birden izlenirken kameranın işlemcisi %45'ten %60'a çıktı; bellek değişmedi, kayıt sürdü.

## Güvenlik
- Karttaki okuyucu (`recserve`) yalnızca `mqtt.conf` içindeki `HOST` adresine yanıt verir, **salt okunurdur** ve yalnızca kayıt
  adlarını kabul eder. Karttan hiçbir şey silemez.
- Videolar imzalı ve süreli adreslerle açılır; oturum açmamış biri izleyemez.
- Ağ diski koparsa kayıtlar Home Assistant'ın **kendi diskine taşmaz**. Kurulum ağ diskine bir işaret dosyası koyar; dosya
  görünmüyorsa kayıt başlamaz. (Klasör olarak ağ diski yerine sunucudaki bir klasörü seçerseniz elbette oraya yazılır.)

## Bilinen sınırlar
- Kamera kendi dönerken de hareket algılar, çizgide koyu mavi görünür.
- Yazılmakta olan son dakika listede yoktur, dakika bitince eklenir.
- Hareket bilgisi kameranın günlüğünden okunur; bunun için `debug_log` açık olmalıdır (kurulum betiği açar).
- `HOST`, Home Assistant'ın çalıştığı makine olmalıdır. MQTT sunucunuz başka makinedeyse karttan izleme çalışmaz.
