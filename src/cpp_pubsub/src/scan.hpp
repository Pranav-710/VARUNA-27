#ifndef CPP_PUBSUB_SCAN_HPP_
#define CPP_PUBSUB_SCAN_HPP_

#include <algorithm>
#include <cmath>
#include <limits>
#include "sensor_msgs/msg/laser_scan.hpp"

namespace varuna
{
struct ScanSummary
{
  float nearest = std::numeric_limits<float>::infinity();
  float bearing = 0;
  float left = std::numeric_limits<float>::infinity();
  float right = std::numeric_limits<float>::infinity();

  bool has_front() const {return std::isfinite(left) || std::isfinite(right);}
};

// The LD19 reports a full revolution, often starting at 0. Use angles,
// not array halves. ROS laser frames have +x forward and +y to the left.
inline ScanSummary summarize(const sensor_msgs::msg::LaserScan & scan)
{
  ScanSummary result;
  if (!std::isfinite(scan.angle_min) || !std::isfinite(scan.angle_increment) ||
    scan.angle_increment == 0 || !(scan.range_max > scan.range_min))
  {
    return result;
  }
  constexpr double pi = 3.14159265358979323846;
  for (size_t i = 0; i < scan.ranges.size(); ++i) {
    const float d = scan.ranges[i];
    if (!std::isfinite(d) || d <= 0 || d < scan.range_min || d > scan.range_max) {
      continue;
    }
    const double angle = std::remainder(scan.angle_min + double(i) * scan.angle_increment, 2 * pi);
    if (d < result.nearest) {
      result.nearest = d;
      result.bearing = angle;
    }
    if (std::abs(angle) <= pi / 2 + 1e-6) {
      auto & side = angle >= 0 ? result.left : result.right;
      side = std::min(side, d);
    }
  }
  return result;
}
}  // namespace varuna
#endif  // CPP_PUBSUB_SCAN_HPP_
