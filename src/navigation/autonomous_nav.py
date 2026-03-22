#!/usr/bin/env python3
"""
Autonomous Navigation System — Main Navigation Node
M.Tech Project | Robotics & AI | Nirma University
"""

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist, PoseStamped
from nav_msgs.msg import OccupancyGrid, Odometry
from sensor_msgs.msg import LaserScan, Image
import numpy as np
import cv2
from ultralytics import YOLO
from .path_planner import PathPlanner
from .obstacle_avoidance import ObstacleAvoider
from .utils.config import RobotConfig


class AutonomousNavigator(Node):
    """
    Main ROS2 node for autonomous wheeled robot navigation.
    Integrates object detection, SLAM, and path planning.
    """

    def __init__(self):
        super().__init__('autonomous_navigator')
        self.config = RobotConfig()

        # Load YOLOv8 model
        self.get_logger().info("Loading YOLOv8 model...")
        self.detector = YOLO(self.config.MODEL_PATH)

        # Initialize modules
        self.path_planner    = PathPlanner(self.config)
        self.obstacle_avoider = ObstacleAvoider(self.config)

        # State
        self.current_pose    = None
        self.occupancy_map   = None
        self.detected_objects = []
        self.is_navigating   = False

        # Publishers
        self.cmd_vel_pub = self.create_publisher(Twist, '/cmd_vel', 10)

        # Subscribers
        self.create_subscription(LaserScan,       '/scan',         self.lidar_callback,  10)
        self.create_subscription(Image,           '/camera/image', self.camera_callback, 10)
        self.create_subscription(Odometry,        '/odom',         self.odom_callback,   10)
        self.create_subscription(OccupancyGrid,   '/map',          self.map_callback,    10)

        # Timer — control loop at 10 Hz
        self.create_timer(0.1, self.control_loop)
        self.get_logger().info("Autonomous Navigator initialized ✅")

    # ------------------------------------------------------------------
    # Callbacks
    # ------------------------------------------------------------------

    def lidar_callback(self, msg: LaserScan):
        """Process LiDAR scan for obstacle detection."""
        self.obstacle_avoider.update_scan(msg)

    def camera_callback(self, msg: Image):
        """Run YOLOv8 object detection on camera frame."""
        # Convert ROS Image to OpenCV
        frame = np.frombuffer(msg.data, dtype=np.uint8).reshape(
            msg.height, msg.width, -1)

        results = self.detector(frame, conf=self.config.DETECTION_CONF)
        self.detected_objects = []

        for r in results:
            for box in r.boxes:
                cls_id   = int(box.cls[0])
                conf     = float(box.conf[0])
                label    = self.detector.names[cls_id]
                bbox     = box.xyxy[0].tolist()
                self.detected_objects.append({
                    'label': label, 'confidence': conf, 'bbox': bbox
                })

        if self.detected_objects:
            self.get_logger().info(
                f"Detected: {[o['label'] for o in self.detected_objects]}")

    def odom_callback(self, msg: Odometry):
        """Update current robot pose from odometry."""
        self.current_pose = msg.pose.pose

    def map_callback(self, msg: OccupancyGrid):
        """Update occupancy map from SLAM."""
        self.occupancy_map = msg

    # ------------------------------------------------------------------
    # Control Loop
    # ------------------------------------------------------------------

    def control_loop(self):
        """Main 10 Hz control loop."""
        cmd = Twist()

        if self.obstacle_avoider.obstacle_detected():
            # Priority: avoid obstacles
            cmd = self.obstacle_avoider.get_avoidance_command()
            self.get_logger().warn("Obstacle detected — avoiding!")

        elif self.is_navigating and self.current_pose:
            # Follow planned path
            cmd = self.path_planner.get_velocity_command(self.current_pose)

        else:
            # Explore: slow forward
            cmd.linear.x  = self.config.EXPLORE_SPEED
            cmd.angular.z = 0.0

        self.cmd_vel_pub.publish(cmd)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def navigate_to(self, goal: PoseStamped):
        """Set a navigation goal and start path following."""
        if self.occupancy_map is None or self.current_pose is None:
            self.get_logger().error("Map or pose not available yet.")
            return False

        success = self.path_planner.plan_path(
            self.current_pose, goal.pose, self.occupancy_map)

        if success:
            self.is_navigating = True
            self.get_logger().info(f"Navigating to goal: {goal.pose.position}")
        else:
            self.get_logger().error("Path planning failed.")
        return success

    def stop(self):
        """Immediately stop the robot."""
        self.cmd_vel_pub.publish(Twist())
        self.is_navigating = False
        self.get_logger().info("Robot stopped.")


def main(args=None):
    rclpy.init(args=args)
    node = AutonomousNavigator()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.stop()
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
