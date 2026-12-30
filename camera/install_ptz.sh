#!/bin/sh
# install_ptz.sh <BILGISAYAR_IP> [autostart] - köprü dosyalarını, reponun ANA KLASÖRÜNDE çalışan
#   `python3 -m http.server 8000` sunucusundan /data içine indirir ve köprüyü başlatır.
#   Önce ./build_tools.sh (bin/ klasörü) ve camera/mqtt.conf (mqtt.conf.example dosyasından) hazır olmalı.
# Yeniden başlatınca da çalışması için 2. değer olarak "autostart" yazın (/data/scripts/post_init.sh kurulur).
# Güncelleme için de aynı komut kullanılır; eski köprü ptz_bridge.sh.bak olarak saklanır.
SRC=http://${1:?kullanim: install_ptz.sh <IP> [autostart]}:8000
set -e
mkdir -p /data/ptz /data/scripts
cd /data/ptz
for f in bin/motorctl3 bin/aibus bin/recserve camera/ptz_bridge.sh camera/mqtt.conf; do n=${f##*/}; wget -q -O $n.new $SRC/$f; done
sh -n ptz_bridge.sh.new
[ -e ptz_bridge.sh ] && cp -p ptz_bridge.sh ptz_bridge.sh.bak
for n in motorctl3 aibus recserve ptz_bridge.sh mqtt.conf; do mv $n.new $n; done
chmod 755 motorctl3 aibus recserve ptz_bridge.sh; chmod 600 mqtt.conf
# sabit RTSP girişi (admin/123456) ve hareket algılayıcı için gerekir; bir kez yeniden başlatınca etkinleşir
[ "$(agetprop persist.app.debug_log)" = true ] || { asetprop persist.app.debug_log true; echo "-- debug_log acildi: kamerayi bir kez yeniden baslatin"; }
echo "-- takip ayarlari:"; for p in figure pet voice roaming; do echo "  camera_ai_${p}_trace=$(agetprop persist.app.camera_ai_${p}_trace)"; done
if [ "$2" = autostart ]; then wget -q -O /data/scripts/post_init.sh $SRC/camera/post_init.sh; chmod 755 /data/scripts/post_init.sh; echo "-- otomatik baslatma kuruldu"; fi
# çalışan bütün köprüleri ve yardımcılarını durdur; yenisi hepsini kendisi başlatır
for pid in $(ps | grep -E 'ptz_bridge\.sh|mosquitto_sub .*aqara_e1' | grep -v grep | awk '{print $1}'); do kill $pid 2>/dev/null || true; done
kill $(pidof recserve) 2>/dev/null || true
sleep 1
nohup /data/ptz/ptz_bridge.sh </dev/null >/dev/null 2>&1 &
sleep 4; echo "-- kopru gunlugu:"; cat /tmp/ptz_bridge.log
