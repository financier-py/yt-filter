#!/bin/sh
# выпускаем CA для mitmproxy только под адреса YouTube
set -e
# не перетираем: новый CA сломает фильтр всем, у кого уже стоит старый сертификат
if [ -e data/conf/mitmproxy-ca.pem ]; then
    echo "data/conf/mitmproxy-ca.pem уже есть, удалите его сами, если точно нужен новый" >&2
    exit 1
fi
mkdir -p data/conf
cd data/conf
umask 077
openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -keyout ca.key -out ca.crt -config - <<CNF
[req]
distinguished_name = dn
x509_extensions = ext
prompt = no
[dn]
CN = ${1:-yt-filter}
[ext]
basicConstraints = critical, CA:TRUE, pathlen:0
keyUsage = critical, keyCertSign, cRLSign
subjectKeyIdentifier = hash
nameConstraints = critical, permitted;DNS:youtubei.googleapis.com, permitted;DNS:googlevideo.com, permitted;DNS:.googlevideo.com
CNF
cat ca.key ca.crt > mitmproxy-ca.pem
cp ca.crt mitmproxy-ca-cert.pem
rm ca.key
chmod 644 ca.crt mitmproxy-ca-cert.pem
