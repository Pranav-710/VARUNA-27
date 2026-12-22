#include <cmath>
#include "geometry_msgs/msg/twist.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/nav_sat_fix.hpp"
#include "std_msgs/msg/int32.hpp"

// Keep /gps_data as a diagnostic Twist for older displays. Every sample
// contains a full latitude, longitude and heading after both inputs arrive.
int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("gps_data_publisher");
  auto out = node->create_publisher<geometry_msgs::msg::Twist>("/gps_data", 10);
  geometry_msgs::msg::Twist data;
  bool heading_received = false;
  auto imu = node->create_subscription<std_msgs::msg::Int32>(
    "/imu_data", rclcpp::SensorDataQoS(),
    [&](std_msgs::msg::Int32::ConstSharedPtr msg) {
      data.linear.z = msg->data;
      heading_received = true;
    });
  auto gps = node->create_subscription<sensor_msgs::msg::NavSatFix>(
    "/fix", rclcpp::SensorDataQoS(),
    [&](sensor_msgs::msg::NavSatFix::ConstSharedPtr msg) {
      if (msg->status.status < 0 || !std::isfinite(msg->latitude) ||
      !std::isfinite(msg->longitude) || std::abs(msg->latitude) > 90 ||
      std::abs(msg->longitude) > 180)
      {
        return;
      }
      data.linear.x = msg->latitude;
      data.linear.y = msg->longitude;
      if (heading_received) {
        out->publish(data);
      }
    });
  rclcpp::spin(node);
  rclcpp::shutdown();
  return 0;
}
