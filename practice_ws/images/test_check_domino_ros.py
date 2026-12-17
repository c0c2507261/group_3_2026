def main():
    import os
    os.environ.update(ROS_DOMAIN_ID="178", ROS_LOCALHOST_ONLY="1")
    import subprocess, sys, time
    import numpy as np
    import rclpy
    from cv_bridge import CvBridge
    from sensor_msgs.msg import Image
    from geometry_msgs.msg import Twist

    rclpy.init()
    n = rclpy.create_node("domino_check")
    if n.count_subscribers("/cmd_vel"):
        sys.exit("テスト用ドメインが使用中です")
    out = []
    n.create_subscription(Twist, "cmd_vel", lambda m: out.append((m.linear.x,m.angular.z)), 10)
    rgb, depth = [n.create_publisher(Image, "/camera/camera/"+k, 10)
                  for k in ("color/image_raw","depth/image_rect_raw")]
    bridge = CvBridge()
    p = subprocess.Popen([sys.executable,os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_domino_approach_impl.py"),"red","--drive"])
    try:
        for x,z,label,expected in [(150,.7,"右旋回",(0.,-.25)),(100,.6,"前進",(.06,0.)),(100,.3,"停止",(0.,0.))]:
            img = np.zeros((100,200,3),np.uint8)
            img[20:80,x-10:x+11,2] = 255
            out.clear()
            for i in range(120):
                rgb.publish(bridge.cv2_to_imgmsg(img,"bgr8"))
                depth.publish(bridge.cv2_to_imgmsg(np.full((100,200),z,np.float32),"32FC1"))
                rclpy.spin_once(n,timeout_sec=.05)
                if out and np.allclose(out[-1],expected) and (z>.3 or p.poll()!=None):
                    break
                if p.poll()!=None:
                    raise RuntimeError(label)
            else:
                raise RuntimeError(label+" タイムアウト")
            print("PASS",label,out[-1],flush=True)
        if p.wait()!=0:
            raise RuntimeError("到着判定失敗")
        print("ROS 2 模擬テスト OK")
    finally:
        if p.poll() is None:
            p.terminate()
            p.wait()
        n.destroy_node()
        rclpy.shutdown()

if __name__ == "__main__":
    main()
