#include <Arduino.h>
#include <micro_ros_arduino.h>

#include <rcl/rcl.h>
#include <rclc/rclc.h>
#include <rclc/executor.h>

#include <std_msgs/msg/float32.h>

#define STEP_PIN 4
#define DIR_PIN 5

const float steps_per_rev = 6400.0;  // for 1/8 microstepping
const float deg_per_step = 360.0 / steps_per_rev;


rcl_subscription_t angle_sub;
std_msgs__msg__Float32 angle_msg;

rclc_executor_t executor;
rcl_allocator_t allocator;
rcl_node_t node;
rclc_support_t support;

void rotate_stepper(float angle)
{
  int dir = (angle >= 0) ? HIGH : LOW;
  digitalWrite(DIR_PIN, dir);

  int steps = abs(angle / deg_per_step);

  for (int i = 0; i < steps; i++)
  {
    digitalWrite(STEP_PIN, HIGH);
    delayMicroseconds(800);
    digitalWrite(STEP_PIN, LOW);
    delayMicroseconds(800);
  }
}

void angle_callback(const void * msgin)
{
  const std_msgs__msg__Float32 * msg = (const std_msgs__msg__Float32 *)msgin;
  rotate_stepper(msg->data);
}

void setup()
{
  Serial.begin(115200);

  pinMode(STEP_PIN, OUTPUT);
  pinMode(DIR_PIN, OUTPUT);

  set_microros_transports();

  allocator = rcl_get_default_allocator();
  rclc_support_init(&support, 0, NULL, &allocator);

  rclc_node_init_default(&node, "esp_stepper_node", "", &support);

  rclc_subscription_init_default(
      &angle_sub,
      &node,
      ROSIDL_GET_MSG_TYPE_SUPPORT(std_msgs, msg, Float32),
      "stepper_angle");

  rclc_executor_init(&executor, &support.context, 1, &allocator);
  rclc_executor_add_subscription(&executor, &angle_sub, &angle_msg, &angle_callback, ON_NEW_DATA);
}

void loop()
{
  rclc_executor_spin_some(&executor, RCL_MS_TO_NS(10));
  delay(10);
}
