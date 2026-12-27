# ドミノ配置BT 引き継ぎメモ(domino_red / domino_green)

2026-12-27 時点の状態と、次にやることをまとめる。次の作業はこのファイルを読んでから始めること。

## ゴール

- `dominomap_v3` の台座(180度回転済み)に、赤・緑のドミノをそれぞれの色板の上に立てて置く。
- 赤は台座の奥側(-X 側から見て一番奥の色板)に置く。そのため台座の +X 側へ回り込んで置く。
- シミュレーションを実行するときは、ロボットを俯瞰で撮った動画も残す(下の「録画のしかた」)。

## 守ること(ユーザーの指示)

- **.py ファイルは編集しない。** BT の XML などで解決する。使い捨ての計算スクリプトや録画用プログラムをリポジトリの外(コンテナの /tmp など)で動かすのはよい。
- 報告は日本語で行う。
- commit / push はユーザーに頼まれたときだけ行う。
- プロセスを止めるときは、自分で起動したものを PID / プロセスグループで止める。`pkill -f "python3 -u cm1"` は自分の docker exec のシェルまで止めてしまったことがある。

## 変更したファイル

| ファイル | 内容 |
|---|---|
| `practice_ws/worlds/dominomap_v3.wbt` / `.sdf` | DominoBase を180度回転(-X 側から見て 青・緑・赤 の順、赤が奥) |
| `practice_ws/trees/domino_red.xml` | 赤を +X 側から置く BT。各ノードの理由は XML のコメントに書いてある |
| `practice_ws/trees/domino_green.xml` | 緑を -X 側から置く BT(赤と同じ掴み方・置き方) |
| `pytwb_ws/src/cm1/cm1/trees/domino_green.xml` | `/root/practice_ws/trees/domino_green.xml` へのシンボリックリンク(domino_red.xml と同じ形) |

Windows で clone するとき、git の `core.symlinks` が false だとシンボリックリンクが「パスが書かれたテキストファイル」になり、cm1 が読めない。その場合は WSL2 側で clone するか、`practice_ws/trees/` の XML をコピーする。

## BT の流れ(両方共通の部分)

1. ドミノの前へ GoToPose → `ReachObj` → `Open`
2. 掴む: `ArmAngle pick (0, 89, 92, 0, -84, 0)`(先端 26cm 先・高さ 8.5cm、グリッパーの向き 97度)→ `Walk 0.10` → `GripperAngle 0.002` → `Close`
3. 持ち上げ: グリッパーの向き 97度のまま `lift_1..4` で約5cm ずつ上げ、`to_home_half` → `ArmHome`
4. 台座へ移動し、`Watch`(色板の検出)→ `Face` と `Shift` を交互に5回(target を約0.04 ずつ下げる)→ `Face`
5. 置く: `place_approach` → `place_above (j1=1.0, 先端 28cm・高さ15cm)` → `place_down (j1=1.0, 先端 28cm・高さ11.3cm)` → `Open` → `place_leave` → `place_back` → `ArmHome`
6. `Mini_Walk -30`(約18cm 後退)→ 原点へ戻る

- **赤の経路**(地図座標): (2.80, 0.75, 0) → (4.33, 0.75, 90) → (4.95, 1.42, 180) → 視点 (3.83, 1.42, 180)。Shift の最後の target は 0.148。帰りは (4.33, 0.75) と (2.80, 0.75) を通る。
- **緑の経路**: (2.20, 1.42, 0) → 視点 (3.28, 1.42, 0)。Shift の最後の target は 0.12。

## 2026-12-27 の結果(すべて失敗)

| 実行 | 変えたこと | 結果 |
|---|---|---|
| 3 | 元の Pick(底から 6.7cm を掴む)、Walk 0.09 | 運搬中に止まった勢いでドミノが指の中で約90度回り、置けなかった |
| 4 | 重心の高さ(5cm)で掴む | 持ち上げるたびに傾き、ロボットの上に落ちた |
| 5 | 底から 7.5cm、Walk 0.10、底が色板の 5.5mm 上で離す | 運搬中もまっすぐ。色板の真上(0.2/0.5cm ずれ)まで来たが片側がレールに乗り、`Open` しても外れず一緒に持ち上がった |
| 6 | j1=1.5度 | Face で向きを変えたときに 10〜15度傾いた。離せずに持ち上がった |
| 7 | 底から 8.5cm、底がレール上面の 4mm 上で離す | 運搬中に 9mm 下へずれて色板に押し付けた。離せず、そのあと指の関節は閉じたまま(左 -0.0001、右 -0.001) |
| 8 | 底がレール上面の 1.2cm 上で離す、j1=1.0度(赤→緑を続けて実行) | 赤: 離せたが 15度斜めから置き、0.2mm レールにかかって床に落ちた。緑: 接近はほぼ完璧(横 0.4mm、角度 1.2度、26.9cm)だったが、指の中でドミノが左へ 7.5mm ずれていてレールにかかり、離した瞬間に 2cm 横へ動いて一緒に持ち上がった |

動画は Ubuntu 側の `~/Videos/domino_sim/` にある(リポジトリには入れていない)。実行 8 は `2026-12-27_run8_red_green.mp4`。

## 分かっていること

### 幾何

- 地図座標 = ワールド座標 + (-0.0764, -0.0231)
- 台座の中心はワールド (3.6124, 1.4441)。赤の色板の中心はワールド x 3.6724(+X 側から見て一番手前)。
- 色板は 50mm(x) × 60mm(y)、上面の高さ 6mm。レールは y ±32.5mm、内側の間隔 60mm、上面の高さ 16mm。
- ドミノは 20mm(x) × 50mm(y) × 100mm(z)、50g。原点は底面の中心。指は 50mm の幅の面をつまむ。
- 横の許容: ドミノを θ 度斜めに置くと、ドミノの幅方向の半分は 25cosθ + 10sinθ mm になる。θ=0 なら片側 5mm、θ=11度なら約 3.5mm しか余裕がない。
- ロボットの当たり判定は 26.6cm の箱(前端は中心から +13.3cm)。台座の 16mm のレールには乗れない。

### 腕(関節角 → 先端位置)

TF で確認したモデル。角度は鉛直から測る。

```
X0, Z0 = -0.024, 0.2065       # 肩(j2)の位置。base_footprint 基準 [m]
L1, L2, L3 = 0.124, 0.1045, 0.1625   # L3 は j5 から end_effector_link まで
x = X0 + L1*sin(j2) + L2*sin(j2+j3) + L3*sin(j2+j3+j5)
z = Z0 + L1*cos(j2) + L2*cos(j2+j3) + L3*cos(j2+j3+j5)
グリッパーの向き phi = j2+j3+j5(90 = 水平、97 = 7度下向き)
関節の範囲: j2 -97.4〜101.2、j3 -100.8〜106.4(MoveIt の余裕を見て 104 以下で使っている)、j5 -95.6〜102.1
```

- ドミノの向きは掴んだときのグリッパーの向きで決まる。運搬中も置くときも phi を掴んだときと同じ 97 に保つ。
- Walk 0.10 のあと、ドミノの中心は先端より約 2cm 手前にある。先端 28cm で置くと、ドミノはロボット中心から約 26cm 先に来る。
- 底から 8.5cm で掴むと、ホーム姿勢でドミノの底は高さ約 23cm。運搬中に最大 9mm 下へずれた。

### 移動

- Nav2 の costmap は LiDAR だけを使うので、16mm の台座は見えない。台座を避ける経路は waypoint で作っている。
- GoToPose は xy 許容誤差 0.25m の円に入ったところで止まる。台座前の waypoint や視点では、横に 10〜14cm ずれて止まった。そのため赤は 6〜19度斜めから近づいた。
- Shift の最後の target 0.148(赤、+X 側)では、ロボット中心は赤の色板から 26.0cm(3回とも同じ)。緑の 0.12(-X 側)では 26.9cm。
- `Face`(その場での旋回)のときに、ドミノが指の中で 10〜15度傾くことがあった(実行 6、7)。

### グリッパー(ロボットモデル、リポジトリの外)

- `gripper_controller`(GripperActionController)が動かすのは左の指(`gripper_left_joint`)だけ。右の指は `gripper_mimic_node` が「左の指の計測位置」を -0.010〜0.019 に制限して写している。
- 指の LinearMotor は maxForce 2N、maxVelocity 1.0。関節に staticFriction 1.0。minStop / maxStop が無いので、外から押されると範囲の外まで動く。
- 50mm のドミノを掴んだときの関節値は約 -0.001(0 のとき指の間は 52mm)。
- 掴んだドミノは、指の間でロボットの右へ 8mm 〜 左へ 3mm ずれた(実行ごとに違う)。j1 での補正は、ずれが一定でないため効かなかった。

### ドミノが離れない理由(途中まで確認)

- 離れなかったのは、ドミノがレールや色板に当たったとき、または押し付けたときだった。どこにも当たらずに離した実行 8 の赤だけは、指から離れた。
- 離した(`Open`)瞬間に、ドミノは真下に落ちずに指と一緒に横へ動いた(緑 2cm、赤 8.5mm)。
- 実行 5 で離せなかったあとの関節値は、左 +0.0287、右 -0.0306(どちらも範囲外)。計算すると、指の内側の間隔はちょうど 50mm で、その中心がグリッパー中心から 3cm 横にある。ドミノを挟んだまま、指の組ごと横にずれていた。
- 実行 7 で離せなかったあとの関節値は、左 -0.0001、右 -0.001。指は閉じたままだった。
- **推測**: 台座からの反力が弱い指(2N)に勝って指の組を横に押しのける。すると左の指が開けず、右の指は左を写すだけなので開かない。離す瞬間の指の値はまだ時間を追って記録していないので、確定していない。

## 次にやること

1. **離す瞬間の指の動きを記録する**(前回ユーザーに提案し、返事待ち)。`/joint_states` の `gripper_left_joint` と `gripper_right_joint` を、place_down から place_leave まで 0.05 秒ごとに記録する。録画プログラムに足すか、`ros2 topic echo /joint_states` をファイルに書き出す。BT は変えない。
2. 結果に応じて対策を決める。以下はどれも BT の外を変えるので、**ユーザーに確認してから**行う。
   - ロボットモデル(`/root/webots_ws/src/turtlebot3_lime_webots/protos/Turtlebot3Lime.proto`)の指の maxForce を上げる、または minStop / maxStop を付ける。コンテナ内だけの変更はコンテナを作り直すと消える。残すには、パッチをこのリポジトリに入れ、Dockerfile で当てる形にする。
   - Nav2 の xy_goal_tolerance(0.25)を小さくして、台座への接近角を減らす(他のタスクの移動にも影響する)。
   - .py の変更(持ったドミノの位置を測って補正するなど)はユーザーのルールで禁止。
3. BT だけで試せる案(未検証)。
   - `Open` の代わりに `GripperAngle` で少しずつ開く。
   - 台座の前の Face の回数を減らし、旋回でドミノが傾くのを減らす。

## シミュレーションの実行手順(Ubuntu で使った方法)

コンテナ名は Ubuntu では `limesimuldemo_course_group-lime_simul_demo-1`、DISPLAY は `:0` だった。Windows(WSL2)ではコンテナ名や DISPLAY が違う可能性があるので確認すること。

環境設定(コンテナ内の `/tmp/rec/env.sh`):

```bash
source /opt/ros/humble/setup.bash
source /project/lib_ws/install/setup.bash
source /root/turtlebot3_ws/install/setup.bash
source /root/webots_ws/install/setup.bash
export ROS_LOCALHOST_ONLY=1 CYCLONEDDS_URI=/project/resource/cyclonedds.xml RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export WEBOTS_HOME=/usr/local/webots USER=root DISPLAY=:0
export PATH=$PATH:/usr/local/webots:/root/bin
```

起動から BT の実行まで(各プロセスのプロセスグループ ID を `*.pgid` に保存しておき、止めるときに使う):

```bash
# 1. シミュレーション(録画用ワールドを使う。下の「録画のしかた」を参照)
cd /tmp/rec && source env.sh
setsid bash -c 'echo $$ > /tmp/rec/sim.pgid; exec run_all_webots --world /tmp/rec/dominomap_v3_rec.wbt --map /root/practice_ws/maps/dominomap_v2.yaml' > /tmp/rec/run_all.log 2>&1 &

# 2. 自己位置推定の準備ができたら初期位置を送る(ワールド (0,0) = 地図 (-0.076, -0.023))
until grep -q "lifecycle_manager_localization.*Managed nodes are active" /tmp/rec/run_all.log; do sleep 3; done
ros2 topic pub --once -w 1 /initialpose geometry_msgs/msg/PoseWithCovarianceStamped "{header: {frame_id: map}, pose: {pose: {position: {x: -0.076, y: -0.023, z: 0.0}, orientation: {z: 0.0, w: 1.0}}, covariance: [0.01,0,0,0,0,0, 0,0.01,0,0,0,0, 0,0,0,0,0,0, 0,0,0,0,0,0, 0,0,0,0,0,0, 0,0,0,0,0,0.005]}}"

# 3. 録画を始める
setsid bash -c 'echo $$ > /tmp/rec/rec.pgid; exec /usr/local/webots/webots-controller --robot-name=recorder /tmp/rec/recorder.py /tmp/rec/overhead.mp4' > /tmp/rec/recorder.log 2>&1 < /dev/null &

# 4. cm1 を FIFO 経由で動かす(cm1 は入力待ちのプロンプトなので、FIFO に木の名前を書く)
rm -f /tmp/rec/cm1_in; mkfifo /tmp/rec/cm1_in
setsid bash -c 'echo $$ > /tmp/rec/fifo_hold.pgid; exec sleep infinity' > /tmp/rec/cm1_in 2>/dev/null < /dev/null &
cd /root/pytwb_ws/src && setsid bash -c 'echo $$ > /tmp/rec/cm1.pgid; exec python3 -u cm1' < /tmp/rec/cm1_in > /tmp/rec/cm1.log 2>&1 &
echo domino_red > /tmp/rec/cm1_in      # "mission complete" が出たら次へ
echo domino_green > /tmp/rec/cm1_in

# 5. 止める(録画は SIGTERM で mp4 を書き終える。終わる前の mp4 は読めない)
kill -TERM -- -$(cat /tmp/rec/rec.pgid)
echo exit > /tmp/rec/cm1_in; kill -KILL -- -$(cat /tmp/rec/cm1.pgid); kill -TERM -- -$(cat /tmp/rec/fifo_hold.pgid)
kill -INT -- -$(cat /tmp/rec/sim.pgid); sleep 15; kill -TERM -- -$(cat /tmp/rec/sim.pgid)
```

## 録画のしかた(リポジトリの外に作る)

Webots の画面を録画すると、カメラ画像の表示が 3D 画面に重なる。そこで、ワールドのコピーに録画専用のカメラ付き Supervisor を足し、その画像を ffmpeg で mp4 にした。

`/tmp/rec/dominomap_v3_rec.wbt` は `dominomap_v3.wbt` のコピーで、次の2か所だけを変えた。

```
# Viewpoint を次のように変更
  orientation -0.4472 0.4472 0.7746 1.8235
  position 0 -1.4 2.52
  follow "Turtlebot3Lime"
  followType "Tracking Shot"

# ファイルの最後に追加
Robot {
  translation 0 -1.4 2.57
  rotation -0.4472 0.4472 0.7746 1.8235
  name "recorder"
  controller "<extern>"
  supervisor TRUE
  synchronization FALSE
  children [
    Camera {
      name "rec_cam"
      fieldOfView 0.9
      width 1280
      height 720
      near 0.05
      far 40
      antiAliasing TRUE
    }
  ]
}
```

`/tmp/rec/recorder.py` は録画用のプログラム(リポジトリには入れない)。ロボットを斜め上(60度)から追いかけて 20fps の mp4 を書く。あわせて、ロボットとドミノの正確な位置・傾きを 0.5 秒ごとに `/tmp/rec/poses.csv` に書く。上の数値はこの記録から出した。

<details>
<summary>recorder.py</summary>

```python
# Recording helper (outside the repository).
# Follows Turtlebot3Lime from above at 60 degrees and writes the camera to mp4.
import signal, subprocess, sys, math
from controller import Supervisor

sup = Supervisor()
ts = int(sup.getBasicTimeStep())
PERIOD = 50  # ms of simulation time per frame -> 20 fps
cam = sup.getDevice('rec_cam')
cam.enable(PERIOD)
W, H = cam.getWidth(), cam.getHeight()
children = sup.getRoot().getField('children')
tb = None
doms = {}
for i in range(children.getCount()):
    n = children.getMFNode(i)
    f = n.getField('name')
    if f is None:
        continue
    if f.getSFString() == 'Turtlebot3Lime':
        tb = n
    elif f.getSFString() in ('obj_2_DominoRed', 'obj_1_DominoGreen'):
        doms[f.getSFString().split('_')[-1]] = n
if tb is None:
    print('robot not found', flush=True)
    sys.exit(1)
tr = sup.getSelf().getField('translation')
plog = open('/tmp/rec/poses.csv', 'w')
plog.write('t,rob_x,rob_y,rob_yaw,' + ','.join(f'{k}_x,{k}_y,{k}_z,{k}_tilt' for k in sorted(doms)) + '\n')
OFF = (0.0, -1.1, 2.06)
out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/rec/overhead.mp4'
ff = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgra',
                       '-s', f'{W}x{H}', '-r', str(1000 // PERIOD), '-i', '-',
                       '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23',
                       '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out],
                      stdin=subprocess.PIPE)
stop = False
def handler(*_):
    global stop
    stop = True
signal.signal(signal.SIGTERM, handler)
signal.signal(signal.SIGINT, handler)
p = tb.getPosition()
cur = [p[0] + OFF[0], p[1] + OFF[1], OFF[2]]
last = -1
last_log = -1
frames = 0
while not stop and sup.step(ts) != -1:
    p = tb.getPosition()
    tgt = (p[0] + OFF[0], p[1] + OFF[1], OFF[2])
    cur = [c + 0.05 * (t - c) for c, t in zip(cur, tgt)]
    tr.setSFVec3f(cur)
    half = int(sup.getTime() * 2)
    if half != last_log:
        last_log = half
        R = tb.getOrientation()
        row = [round(sup.getTime(), 1), round(p[0], 4), round(p[1], 4), round(math.degrees(math.atan2(R[3], R[0])), 1)]
        for name in sorted(doms):
            q = doms[name].getPosition(); O = doms[name].getOrientation()
            row += [round(q[0], 4), round(q[1], 4), round(q[2], 4), round(math.degrees(math.acos(max(-1.0, min(1.0, O[8])))), 1)]
        plog.write(','.join(map(str, row)) + '\n'); plog.flush()
    k = int(round(sup.getTime() * 1000)) // PERIOD
    if k != last:
        last = k
        img = cam.getImage()
        if img:
            ff.stdin.write(img)
            frames += 1
            if frames % 200 == 1:
                cam.saveImage('/tmp/rec/snap.jpg', 80)
ff.stdin.close()
ff.wait()
print('done frames', frames, flush=True)
```

</details>

- `poses.csv` の列は `t, rob_x, rob_y, rob_yaw, DominoGreen_x/y/z/tilt, DominoRed_x/y/z/tilt`(ワールド座標、ドミノの z は底面の高さ、tilt は鉛直からの傾き)。
- 動画の時刻は「シミュレーション時刻 − 録画開始時刻(poses.csv の最初の t、約 49 秒)」。
