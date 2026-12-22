#include "rclcpp/rclcpp.hpp"
#include "scan.hpp"

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("lidar_min_distance");
  auto sub = node->create_subscription<sensor_msgs::msg::LaserScan>(
    "/scan", rclcpp::SensorDataQoS(),
    [logger = node->get_logger()](sensor_msgs::msg::LaserScan::ConstSharedPtr msg) {
      const auto scan = varuna::summarize(*msg);
      if (std::isfinite(scan.nearest)) {
        RCLCPP_INFO(logger, "Nearest: %.3f m at %.1f deg", scan.nearest, scan.bearing * 180 / M_PI);
      } else {
        RCLCPP_WARN(logger, "No valid range in scan");
      }
    });
  rclcpp::spin(node);
  rclcpp::shutdown();
  return 0;
}
