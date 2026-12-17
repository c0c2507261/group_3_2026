"""Drive the TurtleBot3 Lime arm through the Webots domino demonstration."""

import os
from math import atan2, ceil, pi
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
from controller import Supervisor
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from domino_commands import DecisionError, Planner


ARM_MODEL = Path(
    "/root/webots_ws/src/turtlebot3_lime_webots/resource/turtlebot3_lime_webots.urdf"
)
JOINT_NAMES = tuple(f"joint{number}" for number in range(1, 7))
GRIPPER_NAMES = ("gripper_left_joint", "gripper_right_joint")

DOMINO_COUNT = 5
TABLE_HEIGHT = 0.112
DOMINO_HEIGHT = 0.060
ROW_START = np.array([0.155, -0.132, TABLE_HEIGHT + DOMINO_HEIGHT / 2 + 0.001])
ROW_DIRECTION = np.array([0.0, -1.0, 0.0])
ROW_INTERVAL = 0.030 * ROW_DIRECTION
ROW_ROTATION = Rotation.from_rotvec([0.0, 0.0, -pi / 2]).as_matrix()
RELEASE_CLEARANCE = np.array([0.0, 0.0, 0.006])
RELEASE_SLIP_MARGIN = np.array([0.0, 0.0, 0.005])
NEAR_ROW_CLEARANCE = np.array([0.0, 0.0, 0.014])

# The front faces of the Webots gripper fingers extend to z=0.1357 in link7.
# Target the grip point slightly behind the faces to catch the domino on both sides.
GRIP_POINT = np.array([0.0, 0.0, 0.129])
VERTICAL_GRIP = Rotation.from_rotvec([0.0, pi, 0.0]).as_matrix()
RAISE = np.array([0.0, 0.0, 0.043])
PILE_APPROACH_HEIGHT = 0.120
TRAY_CENTER = np.array([0.168, 0.068])
TRAY_PICK_TOLERANCE = np.array([0.014, 0.019])
PILE_SEED = np.array([0.34, 0.94, 0.48, 0.0, 1.72, 0.34])
# The near slots need a turning point that keeps the arm off the table edge.
NEAR_TRANSFER = np.array([0.15, 0.45, 0.92, -0.60, 1.30, 1.0])
RETURN_CLEARANCE = np.array([-0.20, 0.20, 0.80, 0.0, -0.40, 0.0])
# Joint seeds for the three far slots. The two near slots use a Cartesian approach.
PLACEMENT_SEEDS = (
    [-0.09, 1.11, 1.32, 1.51, -1.51, -0.72],
    [-0.25, 1.14, 1.24, 1.39, -1.40, -0.75],
    [-0.40, 1.20, 1.09, 1.30, -1.27, -0.81],
)
PUSH_SEEDS = {
    2: [-0.116, 1.085, 1.315, 1.532, -1.441, -0.743],
    4: [0.203, 0.993, 1.293, -1.306, 1.607, 2.309],
}


class DemoError(RuntimeError):
    pass


class PickupError(DemoError):
    """The gripper is back above the tray and can safely attempt another pick."""


def orientation(node):
    return np.asarray(node.getOrientation()).reshape(3, 3)


def read_vector(element, attribute):
    return np.fromstring(element.get(attribute, "0 0 0"), sep=" ")


class Arm:
    def __init__(self, robot):
        self.robot = robot
        self.timestep = int(robot.getBasicTimeStep())
        self.body = robot.getSelf()
        self.motors = [robot.getDevice(name) for name in JOINT_NAMES]
        self.sensors = [motor.getPositionSensor() for motor in self.motors]
        self.gripper = [robot.getDevice(name) for name in GRIPPER_NAMES]
        for motor in self.motors:
            motor.setControlPID(45.0, 0.0, 0.0)
            motor.setVelocity(0.85)
        for sensor in self.sensors:
            sensor.enable(self.timestep)
        for motor in self.gripper:
            motor.setVelocity(0.055)
            motor.setControlPID(30.0, 0.0, 0.0)
        for side in ("left", "right"):
            robot.getDevice(f"wheel_{side}_joint").setPosition(0.0)

        self.lower = np.array([motor.getMinPosition() for motor in self.motors])
        self.upper = np.array([motor.getMaxPosition() for motor in self.motors])
        joints = {
            joint.attrib["name"]: joint
            for joint in ElementTree.parse(ARM_MODEL).getroot().findall("joint")
        }
        self.base_offset = sum(
            read_vector(joints[name].find("origin"), "xyz")
            for name in ("base_joint", "base_fixed")
        )
        self.offsets = [read_vector(joints[name].find("origin"), "xyz") for name in JOINT_NAMES]
        self.axes = [read_vector(joints[name].find("axis"), "xyz") for name in JOINT_NAMES]

    def step(self, seconds):
        for _ in range(ceil(seconds * 1000 / self.timestep)):
            if self.robot.step(self.timestep) == -1:
                raise SystemExit(0)

    def joints(self):
        return np.array([sensor.getValue() for sensor in self.sensors])

    def forward(self, joints):
        position = self.base_offset.copy()
        rotation = np.eye(3)
        for offset, axis, angle in zip(self.offsets, self.axes, joints):
            position += rotation @ offset
            rotation = rotation @ Rotation.from_rotvec(axis * angle).as_matrix()
        return position + rotation @ GRIP_POINT, rotation

    def pose(self):
        position, rotation = self.forward(self.joints())
        base_rotation = orientation(self.body)
        return np.array(self.body.getPosition()) + base_rotation @ position, base_rotation @ rotation

    def solve(self, position, rotation, current):
        base_rotation = orientation(self.body)
        target_position = base_rotation.T @ (position - np.array(self.body.getPosition()))
        target_rotation = base_rotation.T @ rotation

        def residual(values):
            actual_position, actual_rotation = self.forward(values)
            angular_error = Rotation.from_matrix(target_rotation.T @ actual_rotation).as_rotvec()
            return np.r_[actual_position - target_position, 0.12 * angular_error]

        shoulder_seed = np.arctan2(target_position[1], target_position[0])
        seeds = (
            current,
            [shoulder_seed, 0.5, 1.6, 0.0, 1.2, -shoulder_seed],
            [shoulder_seed, 1.3, 0.8, 0.0, -0.5, -shoulder_seed],
            [shoulder_seed, 1.5, -0.8, 0.0, 0.8, -shoulder_seed],
        )
        for seed in seeds:
            result = least_squares(
                residual, np.clip(seed, self.lower, self.upper),
                bounds=(self.lower, self.upper), max_nfev=85,
            )
            if np.linalg.norm(result.fun) < 0.0015:
                return result.x
        raise DemoError(f"Cannot reach grip point {position.round(3).tolist()} m")

    def move(self, position, rotation):
        goal = self.solve(position, rotation, self.joints())
        self.move_joints(goal, f"grip point {position.round(3).tolist()} m")

    def move_joints(self, goal, target, tolerance=0.005):
        current = self.joints()
        distances = np.abs(goal - current)
        duration = max(0.10, np.max(distances) / 0.60)
        for motor, angle, distance in zip(self.motors, goal, distances):
            motor.setVelocity(max(0.025, float(distance / duration)))
            motor.setPosition(float(angle))
        seconds = 2.0 + duration
        for _ in range(ceil(seconds * 1000 / self.timestep)):
            self.step(self.timestep / 1000)
            if np.max(np.abs(self.joints() - goal)) < tolerance:
                self.step(0.08)
                return
        error = np.degrees(self.joints() - goal).round(2).tolist()
        raise DemoError(f"Arm did not reach {target} (joint errors: {error} deg)")

    def move_joint_path(self, goal, track=None):
        start = self.joints()
        segments = ceil(np.max(np.abs(goal - start)) / 0.10)
        for fraction in np.linspace(0.0, 1.0, segments + 1)[1:]:
            angles = start + fraction * (goal - start)
            self.move_joints(angles, f"transfer angles {angles.round(2).tolist()}", tolerance=0.009)
            if track:
                track()

    def move_straight(self, start, end, rotation):
        segments = max(1, ceil(np.linalg.norm(end - start) / 0.012))
        for ratio in np.linspace(0.0, 1.0, segments + 1)[1:]:
            self.move(start + ratio * (end - start), rotation)

    def move_path(self, end, rotation, track=None):
        start, initial_rotation = self.pose()
        turn = Rotation.from_matrix(initial_rotation.T @ rotation).as_rotvec()
        segments = ceil(max(np.linalg.norm(end - start) / 0.015, np.linalg.norm(turn) / 0.17))
        for fraction in np.linspace(0.0, 1.0, segments + 1)[1:]:
            intermediate_rotation = initial_rotation @ Rotation.from_rotvec(turn * fraction).as_matrix()
            self.move(start + fraction * (end - start), intermediate_rotation)
            if track:
                track()

    def grip(self, closed):
        for motor in self.gripper:
            motor.setPosition(motor.getMinPosition() if closed else motor.getMaxPosition())
        self.step(0.65)


def describe(robot, message, color=0xFFFFFF):
    print(message, flush=True)
    robot.setLabel(0, message, 0.02, 0.02, 0.065, color, 0.0, "Arial")


def pick_from_stack(arm, domino, previous_slot, demo_drop=False):
    center = np.array(domino.getPosition())
    width_axis = orientation(domino)[:, 1]
    yaw = atan2(-width_axis[0], width_axis[1])
    tool_rotation = Rotation.from_rotvec([0.0, 0.0, yaw]).as_matrix() @ VERTICAL_GRIP
    # Enter the selected layer from above. The approach also clears the pile on retreat.
    tray_clearance = 0.006 if center[2] < 0.046 else 0.002
    take = center + np.array([0.0, 0.0, tray_clearance])
    above = take.copy()
    above[2] = PILE_APPROACH_HEIGHT
    goal = arm.solve(above, tool_rotation, PILE_SEED)
    if previous_slot is not None:
        arm.move_joint_path(NEAR_TRANSFER if previous_slot < 2 else RETURN_CLEARANCE)
    arm.move_joint_path(goal)
    arm.move_straight(above, take, tool_rotation)
    arm.grip(closed=True)
    if demo_drop:
        drop_position = take + np.array([0.0, 0.0, 0.008])
        arm.move_straight(take, drop_position, tool_rotation)
        arm.grip(closed=False)
        arm.move_straight(drop_position, above, tool_rotation)
        raise PickupError("Test drop: opened the gripper over the tray")
    arm.move_straight(take, above, tool_rotation)

    new_center = np.array(domino.getPosition())
    tool_center, tool_rotation = arm.pose()
    if new_center[2] - center[2] < 0.015 or np.linalg.norm(new_center - tool_center) > 0.028:
        raise PickupError(
            f"Could not lift {domino.getField('name').getSFString()} from the pile "
            f"({center.round(3).tolist()} to {new_center.round(3).tolist()} m)"
        )

    object_in_hand = tool_rotation.T @ (new_center - tool_center)
    object_rotation_in_hand = tool_rotation.T @ orientation(domino)
    return object_in_hand, object_rotation_in_hand


def place_domino(arm, domino, slot_number, object_in_hand, object_rotation_in_hand):
    def track():
        tool_position, _ = arm.pose()
        offset = np.asarray(domino.getPosition()) - tool_position
        if np.linalg.norm(offset) > 0.028:
            raise DemoError(f"Dropped a domino near grip point {tool_position.round(3).tolist()} m")

    slot = ROW_START + slot_number * ROW_INTERVAL
    tool_rotation = ROW_ROTATION @ object_rotation_in_hand.T
    release = slot + RELEASE_CLEARANCE - tool_rotation @ object_in_hand
    above = release + RAISE
    if slot_number == 1:
        above += NEAR_ROW_CLEARANCE
    if slot_number < 2:
        arm.move_joint_path(NEAR_TRANSFER, track)
        # Straight joint interpolation can dip toward an adjacent domino at the near slots.
        arm.move_path(above, tool_rotation, track)
    else:
        goal = arm.solve(above, tool_rotation, PLACEMENT_SEEDS[slot_number - 2])
        arm.move_joint_path(goal, track)

    # The domino can shift slightly between the physical jaws as the wrist turns.
    tool_position, actual_rotation = arm.pose()
    offset = np.asarray(domino.getPosition()) - tool_position
    if np.linalg.norm(offset) > 0.028:
        raise DemoError("Dropped a domino during transfer")
    tool_rotation = ROW_ROTATION @ orientation(domino).T @ actual_rotation
    slip_margin = RELEASE_SLIP_MARGIN if slot_number >= 2 else 0.0
    release = slot + RELEASE_CLEARANCE + slip_margin - tool_rotation @ actual_rotation.T @ offset
    arm.move_path(release, tool_rotation, track)

    # Check the alignment again after lowering, when the load can settle in the fingers.
    center = np.asarray(domino.getPosition())
    correction = slot - center
    if np.linalg.norm(correction[:2]) > 0.004:
        correction[2] = max(0.0, correction[2] + 0.003)
        tool_position, tool_rotation = arm.pose()
        arm.move_path(tool_position + correction, tool_rotation, track)
    release, tool_rotation = arm.pose()
    arm.grip(closed=False)
    # The nearest slot has less upward reach in the horizontal placing pose.
    clearance = np.array([0.0, 0.0, 0.020]) if slot_number == 0 else RAISE
    clear_position = release + clearance - slip_margin
    arm.move_straight(release, clear_position, tool_rotation)
    if slot_number == 2:
        # Lift the open fingers above the third domino before the sideways return swing.
        extra_clearance = 0.006 * ROW_DIRECTION + np.array([0.0, 0.0, 0.023])
        arm.move_straight(clear_position, clear_position + extra_clearance, tool_rotation)
    arm.step(0.25)
    check_placement(domino, slot)


def check_placement(domino, slot):
    position_error = np.linalg.norm(np.array(domino.getPosition()) - slot)
    rotation = orientation(domino)
    alignment = abs(ROW_DIRECTION @ rotation[:, 0])
    if position_error > 0.012 or rotation[2, 2] < 0.96 or alignment < 0.90:
        actual = np.round(domino.getPosition(), 3).tolist()
        raise DemoError(
            f"Domino at {actual} m missed {slot.round(3).tolist()} m "
            f"(upright: {rotation[2, 2]:.2f}, alignment: {alignment:.2f})"
        )


def topple_row(arm, row):
    first = np.array(row[0].getPosition())
    start = first - 0.025 * ROW_DIRECTION
    start[2] = TABLE_HEIGHT + 0.051
    finish = start + 0.031 * ROW_DIRECTION
    # A shallower two-piece push keeps the wrist within the same joint branch for the whole stroke.
    pitch = 94 if len(row) == 2 else 100
    rotation = ROW_ROTATION @ Rotation.from_rotvec([0.0, pitch * pi / 180, 0.0]).as_matrix()
    approach = start + np.array([0.0, 0.0, 0.014])
    first_slot = DOMINO_COUNT - len(row)
    if first_slot == 0:
        clear_position, _ = arm.pose()
        arm.move_path(clear_position, rotation)
        arm.move_path(approach, rotation)
    else:
        # Retreat with open fingers before changing the wrist orientation over a shorter row.
        arm.move_joint_path(NEAR_TRANSFER if first_slot < 2 else RETURN_CLEARANCE)
        seed = PUSH_SEEDS.get(len(row), arm.joints())
        arm.move_joint_path(arm.solve(approach, rotation, seed))
    arm.grip(closed=True)
    arm.move_straight(approach, start, rotation)
    arm.move_straight(start, finish, rotation)
    arm.move_straight(finish, start, rotation)
    arm.step(2.0)
    return sum(abs(orientation(domino)[2, 2]) < 0.7071 for domino in row)


class DominoDemo:
    def __init__(self, arm, planner=None, demo_drop=False):
        self.arm = arm
        self.planner = planner
        self.demo_drop = demo_drop
        self.remaining = [
            arm.robot.getFromDef(f"DOMINO_{index}") for index in range(1, DOMINO_COUNT + 1)
        ]
        self.row = []
        self.target = None
        arm.grip(closed=False)
        arm.step(0.4)

    def tray_pieces(self):
        pieces = []
        for domino in self.remaining:
            position = np.asarray(domino.getPosition())
            above_tray = np.all(np.abs(position[:2] - TRAY_CENTER) <= TRAY_PICK_TOLERANCE)
            if above_tray and 0.034 <= position[2] <= 0.105 and abs(orientation(domino)[2, 2]) < 0.25:
                pieces.append(domino)
        return sorted(pieces, key=lambda piece: piece.getPosition()[2], reverse=True)

    def pick(self, slot_number):
        candidates = self.tray_pieces()
        needed = self.target - len(self.row)
        if len(candidates) < needed:
            raise DemoError(f"Only {len(candidates)} reachable in the tray for {needed} slots")
        domino = candidates[0]
        previous_slot = slot_number + 1 if self.row else None
        inject_drop, self.demo_drop = self.demo_drop, False
        try:
            grip = pick_from_stack(self.arm, domino, previous_slot, demo_drop=inject_drop)
        except PickupError as error:
            if self.planner is None:
                raise
            self.arm.grip(closed=False)
            self.arm.step(0.3)
            candidates = self.tray_pieces()
            options = ["stop"]
            if len(candidates) >= needed:
                if candidates[0] == domino:
                    options.append("retry")
                elif domino not in candidates:
                    options.append("another")
            choice = self.planner.choose_recovery(
                tuple(options), len(self.row), self.target, str(error)
            )
            describe(self.arm.robot, f"Recovery decision: {choice}. {error}")
            if choice == "stop":
                raise DemoError(
                    f"{error}. Recovery stopped with {len(candidates)} in the tray and {needed} still needed"
                ) from error
            domino = candidates[0]
            grip = pick_from_stack(self.arm, domino, previous_slot=None)
        return domino, grip

    def arrange(self, count):
        if self.target is not None:
            raise DecisionError("すでに並べています。倒す場合は『倒して』と入力してください。")
        available = len(self.tray_pieces())
        count = available if count is None else count
        if not 1 <= count <= available:
            raise DecisionError(f"トレーから取れるドミノは{available}枚です。枚数を指定し直してください。")
        self.target = count
        slots = range(DOMINO_COUNT - count, DOMINO_COUNT)
        for slot_number in reversed(slots):
            describe(self.arm.robot, f"Picking domino {len(self.row) + 1}/{count}")
            domino, grip = self.pick(slot_number)
            place_domino(self.arm, domino, slot_number, *grip)
            self.row.insert(0, domino)
            self.remaining.remove(domino)
            position = np.round(domino.getPosition(), 3).tolist()
            print(f"Placed {len(self.row)}/{count} at {position} m", flush=True)
        self.check_row()

    def check_row(self):
        start_slot = DOMINO_COUNT - len(self.row)
        for slot_number, domino in enumerate(self.row, start=start_slot):
            check_placement(domino, ROW_START + slot_number * ROW_INTERVAL)

    def topple(self):
        if not self.row or len(self.row) != self.target:
            raise DecisionError("先に『ドミノを並べて』と入力してください。")
        # Check again because the world can change while the robot waits for a cue.
        self.check_row()
        describe(self.arm.robot, "Row complete. Pushing the first domino.")
        fallen = topple_row(self.arm, self.row)
        if fallen != len(self.row):
            raise DemoError(f"Only {fallen}/{len(self.row)} dominoes fell")
        describe(self.arm.robot, f"Domino demo complete: {fallen}/{len(self.row)} fallen", 0x70FF85)


def instructions(arm, path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb", buffering=0) as source:
        pending = b""
        while True:
            pending += source.read(4096) or b""
            while b"\n" in pending:
                line, _, pending = pending.partition(b"\n")
                if line == b"\0":
                    return
                text = line.decode("utf-8", errors="replace").strip()
                if text:
                    yield text
            arm.step(0.04)


def run_interactive(demo, command_pipe):
    describe(demo.arm.robot, "Waiting for a domino command in the terminal.")
    for text in instructions(demo.arm, command_pipe):
        try:
            command = demo.planner.interpret(text)
            if command.action == "recovery":
                print("取る途中で落とした場合、トレーから取り直せるかを確認します。", flush=True)
                continue
            if command.action == "arrange":
                demo.arrange(command.count)
                if not command.topple:
                    describe(demo.arm.robot, f"Ready: {len(demo.row)} standing. Waiting for the push cue.")
                    print("「倒して」と入力すると先頭を押します。", flush=True)
                    continue
            demo.topple()
        except DecisionError as error:
            print(f"指示を確認してください。{error}", flush=True)
        else:
            return True
    print("入力が終了しました。", flush=True)
    return False


def main():
    robot = Supervisor()
    command_pipe = os.environ.get("DOMINO_COMMAND_PIPE")
    demo = None
    success = False
    try:
        if command_pipe:
            demo = DominoDemo(Arm(robot), Planner(), demo_drop=os.environ.get("DOMINO_DEMO_DROP") == "1")
            success = run_interactive(demo, command_pipe)
        else:
            demo = DominoDemo(Arm(robot))
            demo.arrange(DOMINO_COUNT)
            demo.topple()
            success = True
    except (DemoError, DecisionError, OSError) as error:
        placed = len(demo.row) if demo else 0
        describe(robot, f"Domino demo stopped after placing {placed}: {error}", 0xFF7755)

    if os.environ.get("DOMINO_CHECK") == "1":
        robot.step(int(robot.getBasicTimeStep()))
        robot.simulationQuit(0 if success else 1)
        return
    while robot.step(int(robot.getBasicTimeStep())) != -1:
        pass


if __name__ == "__main__":
    main()
