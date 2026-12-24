#!/bin/sh
# GPIO18 uses hardware PWM. Only restore audio if this service removed it.
set -eu
marker=/run/matrix-display/restore-audio
case "$1" in
    prepare)
        if [ -d /sys/module/snd_bcm2835 ]; then
            /usr/sbin/rmmod snd_bcm2835
            touch "$marker"
        fi
        ;;
    restore)
        if [ -f "$marker" ]; then
            /usr/sbin/modprobe snd_bcm2835
            rm -f "$marker"
        fi
        ;;
esac
