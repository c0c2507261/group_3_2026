"""Webots用。位置合わせ済みのRGB・深度画像、前方固定カメラ、障害物のない進路を想定。"""
import argparse
import time
import numpy as np
if __package__:
    from .test_domino_target_impl import find_dominoes
else:
    from test_domino_target_impl import find_dominoes


def command(image, depth, color, stop):
    """深度[m] → 状態、カメラ前方距離[m]、前進[m/s]、旋回[rad/s]。"""
    if depth.shape != image.shape[:2]:
        return "shape_error", None, 0., 0.
    targets = find_dominoes(image, color)
    if len(targets) != 1:
        return "lost_or_ambiguous", None, 0., 0.
    x, y, _ = targets[0]
    patch = depth[max(0,y-2):y+3, max(0,x-2):x+3]
    valid = patch[np.isfinite(patch) & (patch > 0)]
    if len(valid) < 13 or np.ptp(valid) > 0.06:
        return "invalid_depth", None, 0., 0.
    z = float(np.median(valid))
    error = (x + 0.5) / depth.shape[1] - 0.5
    if z < stop - .02:
        return "too_close", z, 0., 0.
    if abs(error) > .025:
        return "turn", z, 0., float(np.clip(-1.5*error, -.25, .25))
    if z <= stop + .01:
        return "arrived", z, 0., 0.
    return "forward", z, min(.06, .6*(z-stop)), 0.


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("color", choices=["red","green","blue"])
    p.add_argument("--stop", type=float, default=.30)
    p.add_argument("--drive", action="store_true", help="Webotsで速度指令を送る")
    args = p.parse_args()
    if not .15 <= args.stop <= 2:
        p.error("stop: 0.15〜2 m")
    import rclpy
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import Image
    from geometry_msgs.msg import Twist
    from cv_bridge import CvBridge
    rclpy.init(args=[])
    node = rclpy.create_node("test_domino_approach_impl")
    pub = node.create_publisher(Twist, "cmd_vel", 1) if args.drive else None
    bridge = CvBridge()
    frames = {}

    def send(v=0., w=0.):
        if pub is not None and rclpy.ok():
            msg = Twist()
            msg.linear.x = v
            msg.angular.z = w
            pub.publish(msg)

    def receive(key, msg):
        stamp = msg.header.stamp
        frames[key] = (time.monotonic(), stamp.sec + stamp.nanosec*1e-9, msg)

    for key, path in enumerate(("color/image_raw", "depth/image_rect_raw")):
        node.create_subscription(Image, "/camera/camera/"+path,
                                 lambda msg, k=key: receive(k,msg), qos_profile_sensor_data)
    start = last = time.monotonic()
    stable = 0
    try:
        while rclpy.ok() and time.monotonic()-start < 60:
            rclpy.spin_once(node, timeout_sec=.04)
            now = time.monotonic()
            if now-last > .3:
                send()
                stable = 0
            if len(frames) != 2:
                continue
            a,b = frames[0], frames[1]
            if now-min(a[0],b[0]) > .25 or abs(a[1]-b[1]) > .08 or abs(a[0]-b[0]) > .12:
                send()
                stable = 0
                del frames[0 if a[1]<b[1] else 1]
                continue
            frames.clear()
            image = bridge.imgmsg_to_cv2(a[2], "bgr8")
            depth = bridge.imgmsg_to_cv2(b[2], "passthrough")
            if b[2].encoding == "16UC1":
                depth = depth.astype(np.float32)/1000
            elif b[2].encoding != "32FC1":
                raise ValueError(b[2].encoding)
            state,z,v,w = command(image,depth,args.color,args.stop)
            send(v,w)
            last = now
            print(args.color,state,z,"m",flush=True)
            stable = stable+1 if state=="arrived" else 0
            if stable >= 3:
                return
        raise SystemExit("60秒以内に到着確認できませんでした")
    finally:
        send()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
