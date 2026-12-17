import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"domino_demo"))
from domino_demo import Supervisor, Arm, np, Rotation, pi, orientation
sys.stdout=sys.stderr=open("/tmp/res","w",buffering=1)
robot=Supervisor()
try:
    arm=Arm(robot)
    obj=robot.getFromDef("RED")
    arm.step(.5)
    arm.grip(False)
    p=np.array(obj.getPosition())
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
    arm.move_straight(above,take+[0,0,.001],rot)
    arm.grip(False)
    arm.move_straight(take+[0,0,.001],above,rot)
    arm.step(2)
    assert np.linalg.norm(np.array(obj.getPosition())-p)<.005 and orientation(obj)[2,2]>.99
    print("PASS release",obj.getPosition(),flush=True)
except Exception:
    import traceback
    traceback.print_exc()
finally:
    robot.simulationQuit(0)
