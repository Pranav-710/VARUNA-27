#include <gtest/gtest.h>
#include "../src/scan.hpp"

using sensor_msgs::msg::LaserScan;

static LaserScan scan()
{
  LaserScan msg;
  msg.range_min = 0.02f;
  msg.range_max = 25.0f;
  msg.angle_increment = M_PI / 4;
  return msg;
}

TEST(Scan, FullRevolution)
{
  auto msg = scan();
  msg.ranges = {5, 2, 3, 4, 0.25f, 4, 3, 1, 5};
  const auto result = varuna::summarize(msg);
  EXPECT_FLOAT_EQ(result.left, 2);
  EXPECT_FLOAT_EQ(result.right, 1);
  EXPECT_FLOAT_EQ(result.nearest, 0.25f);
  EXPECT_TRUE(result.has_front());
}

TEST(Scan, InvalidAndEmptyScans)
{
  auto msg = scan();
  EXPECT_FALSE(varuna::summarize(msg).has_front());
  msg.ranges = {0, NAN, INFINITY, -1, 26, 0.001f};
  EXPECT_FALSE(varuna::summarize(msg).has_front());
  EXPECT_FALSE(std::isfinite(varuna::summarize(msg).nearest));
  msg.ranges = {1};
  msg.angle_increment = 0;
  EXPECT_FALSE(varuna::summarize(msg).has_front());
}

TEST(Scan, SignedAngles)
{
  auto msg = scan();
  msg.angle_min = -M_PI / 2;
  msg.ranges = {5, 1, NAN, 3, 7};
  const auto result = varuna::summarize(msg);
  EXPECT_FLOAT_EQ(result.left, 3);
  EXPECT_FLOAT_EQ(result.right, 1);
  EXPECT_NEAR(result.bearing, -M_PI / 4, 1e-6);
}
