#!/usr/bin/env bash
# Sinov serverini qayta ochadi. "bash run.sh 1": darslar o‘tilgan holatda (video, more, topic, lesson, pdf, days guruhlari uchun).
cd "$(dirname "$0")"
pkill -f 'sinov/fake.p[y]'; rm -f /tmp/days /tmp/noai /tmp/upd
(setsid "${PYTHON:-python3}" "$PWD/fake.py" >/tmp/fake.log 2>&1 &); sleep 5
[ -z "$1" ] || "${PYTHON:-python3}" api.py | tail -1
