# профиль для iPhone: python3 mobileconfig.py data/conf/ca.crt > yt-filter.mobileconfig
import base64
import ssl
import sys
import uuid

der = ssl.PEM_cert_to_DER_cert(open(sys.argv[1]).read())

print(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>PayloadContent</key>
  <array>
    <dict>
      <key>PayloadCertificateFileName</key><string>yt-filter.cer</string>
      <key>PayloadContent</key><data>{base64.b64encode(der).decode()}</data>
      <key>PayloadDisplayName</key><string>yt-filter</string>
      <key>PayloadIdentifier</key><string>yt-filter.cert</string>
      <key>PayloadType</key><string>com.apple.security.root</string>
      <key>PayloadUUID</key><string>{str(uuid.uuid4()).upper()}</string>
      <key>PayloadVersion</key><integer>1</integer>
    </dict>
  </array>
  <key>PayloadDisplayName</key><string>yt-filter</string>
  <key>PayloadIdentifier</key><string>yt-filter</string>
  <key>PayloadType</key><string>Configuration</string>
  <key>PayloadUUID</key><string>{str(uuid.uuid4()).upper()}</string>
  <key>PayloadVersion</key><integer>1</integer>
</dict>
</plist>""")
