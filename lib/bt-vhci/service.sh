#!/system/bin/sh
# Load hci_vhci.ko after the active stock Bluetooth core module is available.
MODDIR=${0%/*}
[ "$MODDIR" = "$0" ] && MODDIR=.
LOG="$MODDIR/load.log"
echo "=== bt-vhci start $(date) ===" > "$LOG"

i=0
while [ "$i" -lt 180 ] && [ ! -d /sys/module/bluetooth ]; do
  sleep 1
  i=$((i + 1))
done
if [ ! -d /sys/module/bluetooth ]; then
  echo "bluetooth core not loaded after ${i}s; skip" >> "$LOG"
  exit 0
fi
if [ -d /sys/module/hci_vhci ]; then
  echo "hci_vhci already loaded" >> "$LOG"
  exit 0
fi
if [ -e /dev/vhci ]; then
  echo "/dev/vhci already present" >> "$LOG"
  exit 0
fi

KO="$MODDIR/hci_vhci.ko"
if [ ! -f "$KO" ]; then
  echo "missing $KO" >> "$LOG"
  exit 1
fi

rc=1
if [ -x /system/bin/insmod ]; then
  /system/bin/insmod "$KO" >> "$LOG" 2>&1
  rc=$?
else
  insmod "$KO" >> "$LOG" 2>&1
  rc=$?
fi
if [ "$rc" -ne 0 ]; then
  echo "stock insmod failed rc=$rc" >> "$LOG"
  if [ -x /data/adb/ksud ]; then
    echo "fallback: /data/adb/ksud insmod" >> "$LOG"
    /data/adb/ksud insmod "$KO" >> "$LOG" 2>&1
    rc=$?
  fi
fi

j=0
while [ "$j" -lt 5 ] && [ ! -e /dev/vhci ]; do
  sleep 1
  j=$((j + 1))
done
if [ -e /dev/vhci ]; then
  echo "insmod rc=$rc; /dev/vhci=yes" >> "$LOG"
  ls -l /dev/vhci >> "$LOG" 2>&1
  # Optional for non-root HCI clients:
  # chown 0:1002 /dev/vhci; chmod 0660 /dev/vhci
else
  echo "insmod rc=$rc; /dev/vhci=no" >> "$LOG"
fi
exit "$rc"
