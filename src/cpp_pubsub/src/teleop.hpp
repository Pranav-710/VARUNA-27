#ifndef CPP_PUBSUB_TELEOP_HPP_
#define CPP_PUBSUB_TELEOP_HPP_

#include "joystick.hpp"
#include "rclcpp/rclcpp.hpp"

namespace varuna
{
using Mapping = Twist (*)(const Joy &);

inline int run_teleop(int argc, char ** argv, const char * name, Mapping arm = nullptr)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>(name);
  auto drive_pub = node->create_publisher<Twist>("/cmd_vel1", 10);
  auto drive_sub = node->create_subscription<Joy>(
    arm ? "/joy1" : "/joy", rclcpp::SensorDataQoS(),
    [drive_pub](Joy::ConstSharedPtr msg) {drive_pub->publish(drive(*msg));});
  rclcpp::Subscription<Joy>::SharedPtr arm_sub;
  if (arm) {
    auto arm_pub = node->create_publisher<Twist>("/cmd_vel2", 10);
    arm_sub = node->create_subscription<Joy>(
      "/joy2", rclcpp::SensorDataQoS(),
      [arm_pub, arm](Joy::ConstSharedPtr msg) {arm_pub->publish(arm(*msg));});
  }
  rclcpp::spin(node);
  rclcpp::shutdown();
  return 0;
}
}  // namespace varuna
#endif  // CPP_PUBSUB_TELEOP_HPP_
