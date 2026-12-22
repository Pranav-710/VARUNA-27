#include <gtest/gtest.h>
#include "../src/joystick.hpp"

TEST(Joystick, RejectMalformedMessages)
{
  varuna::Joy joy;
  EXPECT_EQ(varuna::drive(joy), varuna::Twist{});
  EXPECT_EQ(varuna::combined_arm(joy), varuna::Twist{});
  EXPECT_EQ(varuna::nuc_arm(joy), varuna::Twist{});
  joy.axes = {0, 0.5, 0, NAN};
  EXPECT_EQ(varuna::drive(joy), varuna::Twist{});
  joy.axes[3] = 4;
  EXPECT_EQ(varuna::drive(joy), varuna::Twist{});
  joy.axes[3] = 0;
  EXPECT_EQ(varuna::combined_arm(joy), varuna::Twist{});
}

TEST(Joystick, DriveAndArmSigns)
{
  varuna::Joy joy;
  joy.axes = {0, 0.5, 0, -0.25};
  joy.buttons = {0, 0, 0, 0};
  EXPECT_DOUBLE_EQ(varuna::drive(joy).linear.x, 0.5);
  EXPECT_DOUBLE_EQ(varuna::drive(joy).angular.z, -0.25);
  EXPECT_DOUBLE_EQ(varuna::combined_arm(joy).angular.z, 0.25);
  EXPECT_EQ(varuna::nuc_arm(joy), varuna::Twist{});
}

TEST(Joystick, IndependentArmProfiles)
{
  varuna::Joy joy;
  joy.axes = {0, 0.5, 0, -0.25, -1, 0, 1, -1};
  joy.buttons = {1, 0, 0, 1};
  auto current = varuna::combined_arm(joy);
  auto nuc = varuna::nuc_arm(joy);
  EXPECT_DOUBLE_EQ(current.linear.y, 0.5);
  EXPECT_DOUBLE_EQ(current.angular.y, 0.5);
  EXPECT_DOUBLE_EQ(current.angular.z, 0.0);
  EXPECT_DOUBLE_EQ(nuc.linear.y, -1.0);
  EXPECT_DOUBLE_EQ(nuc.angular.y, -1.0);
  EXPECT_DOUBLE_EQ(nuc.angular.z, -0.15);
}
