#!/bin/bash
# usage: render.sh id [w h]
cd /home/user/hft/fig
id=$1; w=${2:-1600}; h=${3:-900}
cat head.html $id.js > _$id.html
echo '</script></body></html>' >> _$id.html
google-chrome --headless=new --no-sandbox --disable-gpu --hide-scrollbars --allow-file-access-from-files \
  --force-device-scale-factor=2 --window-size=$w,$h --virtual-time-budget=4000 \
  --screenshot=/home/user/hft/out/$id.png file:///home/user/hft/fig/_$id.html 2>/dev/null >/dev/null
ls -la /home/user/hft/out/$id.png | awk '{print $5, $9}'
