import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"domino_demo"))
from domino_demo import Supervisor, Arm, np, Rotation, pi, orientation
import os
if "RESULT" in os.environ:
    sys.stdout=sys.stderr=open(os.environ["RESULT"],"w",buffering=1)
robot=Supervisor()
try:
    arm=Arm(robot)
    obj=robot.getFromDef("RED")
    arm.step(.5)
    arm.grip(False)
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"images"))
    from test_domino_target_impl import find_dominoes
    cam=robot.getDevice("cameracolor")
    dep=robot.getDevice("cameradepth")
    wheels=[robot.getDevice("wheel_"+side+"_joint") for side in ("left","right")]
    def drive(speed):
        for w in wheels:
            w.setPosition(float("inf"))
            w.setVelocity(speed)
    for sensor in (cam,dep):
        sensor.enable(arm.timestep)
    arm.step(.3)
    for i in range(500):
        img=np.frombuffer(cam.getImage(),np.uint8).reshape(cam.getHeight(),cam.getWidth(),4)
        target,=find_dominoes(img[:,:,:3],"red")
        x,y,_=target
        z=np.array(dep.getRangeImage()).reshape(dep.getHeight(),dep.getWidth())[y,x]
        if i%10==0: print(i,x,y,z,arm.body.getPosition())
        if not np.isfinite(z): raise ValueError("depth")
        if z<=.231: break
        drive(min(2.,(z-.226)*40))
        arm.step(.064)
    else: raise TimeoutError()
    drive(0)
    arm.step(.4)
    cam.disable()
    dep.disable()
    p=np.array(arm.body.getPosition())+[-.30,0,0]
    p[2]=0
    rot=Rotation.from_euler("ZY",[pi,pi/2]).as_matrix()
    take=p+[0,0,.078]
    above=take+[0,0,.06]
    print("start",p,arm.pose()[0],flush=True)
    arm.move_joint_path(arm.solve(above,rot,arm.joints()))
    arm.move_straight(above,take,rot)
    print("take",arm.pose()[0],obj.getPosition(),flush=True)
    arm.grip(True)
    arm.move_straight(take,above,rot)
    arm.step(2)
    print("lift",obj.getPosition(),orientation(obj)[2,2],flush=True)
    assert obj.getPosition()[2]-p[2] > .05 and orientation(obj)[2,2] > .99

    for i in range(800):
        left=3.32-arm.body.getPosition()[0]
        if i%50==0: print("carry",arm.body.getPosition(),obj.getPosition())
        if left<.004: break
        if obj.getPosition()[2]<.03: raise ValueError("dropped")
        drive(-min(5.,.3+i*.15,left*50))
        arm.step(.08)
    drive(0)
    arm.step(1)
    print("end",arm.body.getPosition(),obj.getPosition())
    for i in range(700):
        R=orientation(arm.body)
        angle=np.arctan2(R[1,0],R[0,0])
        if abs(angle)<.002: break
        speed=np.clip(angle*6,-1.7,1.7)
        wheels[0].setVelocity(float(speed))
        wheels[1].setVelocity(float(-speed))
        arm.step(.032)
    drive(0)
    arm.step(.5)
    print("turned",angle,arm.body.getPosition(),obj.getPosition())
    assert abs(angle)<.01
    end=np.array([3.62,-.012,.0068])
    tip,R=arm.pose()
    goal=end+[0,0,.0785]  # 指先中心と底面の差
    high=goal+[0,0,.05]
    arm.move_straight(tip,high,R)
    arm.move_straight(high,goal,R)
    arm.grip(False)
    arm.move_straight(goal,high,R)
    arm.step(2)
    print("release",obj.getPosition(),orientation(obj)[2,2])
    assert np.linalg.norm(end-obj.getPosition())<.005 and orientation(obj)[2,2]>.99
    print("PASS red")
    # Webots only: raise fingertips above the upright piece before contact.
    arm.move_straight(high,high+[0,0,.065],R)
    arm.step(1)
    assert orientation(obj)[2,2]>.98
    start=arm.body.getPosition()[0]
    drive(-3.)
    arm.step(.8)
    drive(0)
    arm.step(.4)
    arm.grip(True)
    tip,R=arm.pose()
    arm.move_straight(tip,tip+[0,0,.088-tip[2]],R)
    assert orientation(obj)[2,2]>.98
    drive(.55)
    peak=0
    for i in range(450):
        arm.step(.016)
        peak=max(peak,np.linalg.norm(obj.getVelocity()[:3]))
        if orientation(obj)[2,2]<.963 or arm.body.getPosition()[0]-start>.035:
            break
    drive(-.8)
    for i in range(100):
        arm.step(.016)
        peak=max(peak,np.linalg.norm(obj.getVelocity()[:3]))
    drive(0)
    arm.step(2)
    R=orientation(obj)
    center=np.array(obj.getPosition())+.05*R[:,2]
    span=np.abs(R)@np.array([.01,.025,.05])
    print("center",center,"span",span,"peak",peak,"up",R[2,2])
    assert abs(R[2,2])<.1 and peak<1.5
    assert np.all(np.abs(center[:2]-[3.68,-.012])+span[:2]<[.105,.045])
    assert .012<center[2]<.022 and np.linalg.norm(obj.getVelocity()[:3])<.02
    print("PASS")
except Exception:
    import traceback
    traceback.print_exc()
    failed=True
else:
    failed=False
finally:
    drive(0)
    if "RESULT" in os.environ:
        robot.simulationQuit(int(failed))
    else:
        robot.simulationSetMode(robot.SIMULATION_MODE_PAUSE)
