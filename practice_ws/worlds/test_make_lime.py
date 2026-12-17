"""正式版の物体配置を保ち、赤の正面65cmから試すROS 2用ワールドを生成。"""
from pathlib import Path
import re
src = Path(__file__).with_name('dominomap.wbt')
world = src.read_text()
if 'Turtlebot3Lime {' in world:
    raise SystemExit('Lime配置済み')
x,y = map(float,re.search(r'DominoRed\s*\{\s*translation\s+(\S+)\s+(\S+)',world).groups())
header,body = world.split('\n',1)
with src.with_name('test_dominomap_lime.wbt').open('x') as f:
    f.write(header+'\nEXTERNPROTO "/root/webots_ws/src/turtlebot3_lime_webots/protos/Turtlebot3Lime.proto"\n'+body)
    f.write(f'''
Turtlebot3Lime {{
  translation {x+.65:.5f} {y:.5f} 0.002
  rotation 0 0 1 3.14159265
  controller "<extern>"
  controllerArgs [ "" ]
}}
''')
