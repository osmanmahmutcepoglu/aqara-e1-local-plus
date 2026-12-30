# Neler yaptık, nasıl yaptık?

Elde dört Aqara Camera E1 vardı. Güzel kameralar, ama iplerin ucu buluttaydı: internet gidince takip duruyor, kayıtlar yalnızca
Aqara uygulamasında açılıyor, Home Assistant kamerayı ancak uzaktan seyrediyordu.

Bugün aynı kameralar evin içinden yönetiliyor. Dönüyor, takip ediyor, kaydediyor, hareketi bildiriyor. Aqara uygulaması da
yerinde duruyor. Bu sayfa oraya nasıl gelindiğini anlatır; takıldığımız yerler ve hatalarımız dâhil.

> **Temeli atan:** Kamerayı açma yöntemini, motor aracını ve ilk MQTT köprüsünü
> [Fabian Knaack](https://github.com/faabsen/aqara-e1-local) geliştirdi. Aşağıdakiler o temelin üzerine kuruldu.

## 1. Görüntüyü canlı canlı çevirmek
**Dert:** Tavana asılan kamerada görüntü ters çıkıyor. Kameranın kendi ayarı var, ama yalnızca açılışta okunuyor; değiştirince
yeniden başlatmak gerekiyor.

**Çözüm:** Görüntüyü üreten programın (`vidicond`) iç kapısını bulduk ve ayarı doğrudan oraya gönderdik. Görüntü artık **yayın
kesilmeden**, düğmeye basar basmaz dönüyor. İnce bir ayrıntı daha var: görüntü ters dönünce sağ ok sola gitmesin diye oklar da
görüntüyle birlikte dönüyor.

## 2. Kameraya devriye attırmak
Kameranın yazılımında "gezinme" ayarı duruyordu, açtık, kıpırdamadı. Biz de kendi devriyemizi yazdık: kamera kayıtlı konumları
sırayla dolaşıyor, konum yoksa sağı solu tarıyor. Ok tuşuna dokunduğunuz an devriye kenara çekiliyor ve kumanda size geçiyor.

## 3. Güvenlik duvarı olmayan kameraya duvar örmek
**Dert:** Bu kameranın görüntü şifresi internette yazıyor: `admin/123456`. Ev ağına giren herkes evin içini izleyebilir. Modemler
genellikle aynı ağdaki cihazları birbirinden ayıramaz. Kameranın çekirdeğinde de güvenlik duvarı **hiç yok**.

**Çözüm:** Duvar yoksa yolları kapatırız. Kameraya, Home Assistant ve modem dışında ev ağındaki hiçbir adrese giden yol
bırakmadık. Birisi kapıyı çalabilir, ama kamera ona yanıt gönderemez. Aqara uygulaması internet üzerinden çalıştığı için etkilenmedi;
bunu hem Wi-Fi'de hem mobil veride denedik.

**Ve burada bir hata yaptık.** Modem yeniden başlayınca dört kamera birden Home Assistant'tan koptu. Kamera ağ adresini kaybedince
izin verdiğimiz yollar siliniyor, kapattıklarımız kalıyordu; köprü de "duvar yerinde" sanıp düzeltmiyordu. Kamera kendi duvarının
arkasında kilitli kalmıştı.

Hatayı bilgisayarda, yalıtılmış bir ağda yeniden canlandırdık. Yeni sürüm duvarı parça parça denetliyor, eksik varsa baştan örüyor.
Gerçek kamerada modem kesintisini taklit ettik: **bir dakikadan kısa sürede kendi kendine geri döndü.**

## 4. Hafıza kartını yerinden sökmeden okumak
**Dert:** Kayıtlar kameranın içindeki kartta, kamera yüksekte. Kartı çıkarmadan, uygulamayı açmadan geçmişi izlemek istedik.

**Çözüm üç parçadan oluştu:**

1. **Kartın dilini çözdük.** Videoların yanında `data.db` adında ne olduğu belirsiz bir dosya duruyordu. İçini bayt bayt inceledik:
   her 8 bayt bir olay, son bayt türü; 0 video, 1 **hareket**. Uygulamadaki o koyu mavi bölgelerin kaynağı buydu.
2. **Kameraya bir kütüphaneci yerleştirdik.** `recserve`, C ile yazılmış minik bir program. Yalnızca okur, tek adrese yanıt verir,
   kamerayı yormamak için hızını kendisi keser. İki video birden izlenirken işlemci kullanımı %45'ten %60'a çıktı, kayıt aksamadı.
3. **Home Assistant'a zaman çizgisi yaptık.** Kaydırın, dokunun, izleyin. Kayıt açık mavi, hareket koyu mavi. Bir klip bitince
   sıradaki kendiliğinden başlar. Ses hep kapalı açılır.

## 5. Kartı olmayan kameraya hafıza kazandırmak
**Dert:** Dört kameranın ikisinde kart yok. Sunucunun diskini gece gündüz video yazarak yormak da istemedik.

**Çözüm:** Boşta duran eski bir USB diski modeme taktık, SMB ile ev ağına açtık. Home Assistant kameranın görüntüsünü alıp **yeniden
sıkıştırmadan**, birer dakikalık parçalarla oraya yazıyor. Sunucunun işlemcisi neredeyse fark etmiyor.

Diske güvenmek kolay, zor olan diskin **olmadığı** anı düşünmek:

- Fiş çekildi mi? Kayıt durur, sunucunun kendi diski dolmaz.
- Disk geri mi geldi? Kendisi devam eder.
- Yer mi bitiyor? En eski kayıttan başlayarak yer açar.
- Yayın mı dondu? Üç dakika veri gelmezse bağlantıyı yeniler.

## 6. Kartsız kamerada mavi çizgileri kurtarmak
Hareket bilgisi karttaki dosyadan geliyordu; kart yoksa mavi çizgi de olmayacaktı. Vazgeçmeden önce kameranın kendi günlüğünü
dinledik. Kamerayı döndürünce şu satır düştü: `"av_detected" ... "type":"motion"`. Kamera hareketi **kart olmasa da** fark ediyor,
yalnızca kimseye söylemiyordu.

Köprü artık o satırı duyar duymaz Home Assistant'a haber veriyor. Hem mavi çizgiler geldi hem de bedavadan bir **hareket
algılayıcı** kazandık: ışık yakmak, bildirim göndermek için hazır.

## 7. "Tek tek kurma, kendisi yapsın"
İlk sürümde her kamera elle tanıtılıyordu. Bu dört kamerada bile can sıkıcıydı. Şimdi her kamera uyanınca "buradayım, adresim bu"
diyor. Home Assistant onu tanıyor, kartı var mı bakıyor ve kaynağını kendisi seçiyor: kart varsa kart, yoksa disk. Kart bozulursa
diske geçiyor, yeni kart takılınca karta dönüyor. İki yerdeki kayıtlar tek çizgide birleşiyor.

## 8. İnternetsiz ama saati şaşmayan kamera
Kameranın yapay zekâsı, saati bilmiyorsa kafasını çevirmeyi reddediyor. İnternetsiz kamera da saati bilmiyor. Köprü saati Home
Assistant'tan öğreniyor, saat dilimini kameradan okuyor. Sonuç: internet kesikken de çalışan kişi takibi.

## Neleri denedik?
| Ne | Sonuç |
|---|---|
| Dört gerçek kamera, yazılım 4.5.20_0020 | çalışıyor |
| Ev ağına kapatma: yeniden başlatma, Aqara uygulaması (Wi-Fi ve mobil veri) | geçti |
| Modem kesintisinden sonra kendi kendine dönme | geçti, bir dakikadan kısa |
| Karttan izleme: kart yok, kart çekildi, yabancı adres, aynı anda çok istek | geçti |
| Kart ve disk arasında geçiş, bozuk kart, kopan disk, dolu disk (bilgisayarda taklit edildi) | geçti |
| İki kamerayı aynı anda diske kaydetme ve hareketi işaretleme | çalışıyor |

## Neyi henüz bilmiyoruz?
Süslemeden söyleyelim:

- Diske kayıt yeni. **Bir haftalık kesintisiz kullanım henüz görülmedi.**
- Evcil hayvan ve ses takibi anahtarları ayarı değiştiriyor, ama kameranın gerçekten takip ettiği doğrulanmadı.
- Titreme önleme modlarının hangisi 50 Hz, bilinmiyor.
- Başka model veya yazılım sürümünde denenmedi.
- Kamera kendi dönünce de hareket algılıyor.

Siz denerseniz sonucu [yazın](https://github.com/osmanmahmutcepoglu/aqara-e1-local-plus/issues), listeyi birlikte kısaltalım.
