#ifndef CPP_PUBSUB_JOYSTICK_HPP_
#define CPP_PUBSUB_JOYSTICK_HPP_

#include <cmath>
#include <cstddef>
#include <initializer_list>
#include "geometry_msgs/msg/twist.hpp"
#include "sensor_msgs/msg/joy.hpp"

namespace varuna
{
using Joy = sensor_msgs::msg::Joy;
using Twist = geometry_msgs::msg::Twist;

inline bool valid_axes(const Joy & joy, std::initializer_list<size_t> indices)
{
  for (auto i : indices) {
    if (i >= joy.axes.size() || !std::isfinite(joy.axes[i]) || std::abs(joy.axes[i]) > 1) {
      return false;
    }
  }
  return true;
}

inline Twist drive(const Joy & joy)
{
  Twist cmd;
  if (valid_axes(joy, {1, 3})) {
    cmd.linear.x = joy.axes[1];
    cmd.angular.z = joy.axes[3];
  }
  return cmd;
}

inline Twist combined_arm(const Joy & joy)
{
  Twist cmd;
  if (!valid_axes(joy, {1, 3}) || joy.buttons.size() < 4) {
    return cmd;
  }
  const auto & b = joy.buttons;
  if (!b[0] && !b[1] && !b[2] && !b[3]) {
    cmd.linear.x = joy.axes[1];
    cmd.angular.z = -joy.axes[3];
  } else {
    cmd.linear.y = b[0] ? joy.axes[1] : 0;
    cmd.linear.z = b[1] ? joy.axes[1] : 0;
    cmd.angular.x = b[2] ? joy.axes[1] : 0;
    cmd.angular.y = b[3] ? joy.axes[1] : 0;
  }
  return cmd;
}

inline Twist nuc_arm(const Joy & joy)
{
  Twist cmd;
  if (!valid_axes(joy, {1, 4, 6, 7}) || joy.buttons.size() < 4) {
    return cmd;
  }
  const auto & b = joy.buttons;
  cmd.linear.x = joy.axes[1];
  cmd.linear.y = joy.axes[4];
  cmd.linear.z = joy.axes[7];
  cmd.angular.x = joy.axes[6];
  cmd.angular.y = b[3] ? -1.0 : (b[1] ? 1.0 : 0.0);
  cmd.angular.z = b[0] ? -0.15 : (b[2] ? 0.15 : 0.0);
  return cmd;
}
}  // namespace varuna
#endif  // CPP_PUBSUB_JOYSTICK_HPP_
