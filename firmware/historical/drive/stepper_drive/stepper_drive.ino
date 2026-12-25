#include <micro_ros_arduino.h>
#include <rcl/rcl.h>
#include <rclc/rclc.h>
#include <rcl/error_handling.h>
#include <rclc/executor.h>
#include <geometry_msgs/msg/twist.h>
#include <Arduino.h>

#include <stdio.h>
#include <math.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"

// --- Motor Pin Definitions ---
const int pwml = 16; // Left motor PWM pin
const int pwmr = 13; // Right motor PWM pin
const int dirl = 4;  // Left motor direction
const int dirr = 12; // Right motor direction
const int ledb = 2;  // LED for error indication

// Stepper motor pins
const int DIR_PIN = 18;
const int STEP_PIN = 19;
const int ENABLE_PIN = 5;

const float steps_per_rev = 6400.0;  // for 1/8 microstepping
const float deg_per_step = 360.0 / steps_per_rev;

// --- ROS2 Structures ---
rcl_subscription_t subscriber;
rcl_publisher_t pwm_feedback_publisher;
rclc_executor_t executor;
rcl_allocator_t allocator;
rclc_support_t support;
rcl_node_t node;
geometry_msgs__msg__Twist cmd_msg;
geometry_msgs__msg__Twist pwm_feedback_msg;

// --- Error Handling Macros ---
#define RCCHECK(fn) { rcl_ret_t temp_rc = fn; if((temp_rc != RCL_RET_OK)){error_loop();}}
#define RCSOFTCHECK(fn) { rcl_ret_t temp_rc = fn; if((temp_rc != RCL_RET_OK)){}}

// --- Function Prototypes ---
void subscription_callback(const void *msgin);
void controlmotor(float linvelx, float angvelz, float angle);
void rotate_stepper(float angle);
void error_loop();

// --- Error Loop ---
void error_loop() {
  while (1) {
    digitalWrite(ledb, HIGH);
    delay(100);
    digitalWrite(ledb, LOW);
    delay(100);
  }
}

// --- Callback for /cmd_vel ---
void subscription_callback(const void *msgin) {
  const geometry_msgs__msg__Twist *msg = (const geometry_msgs__msg__Twist *)msgin;

  float linvelx = msg->linear.x;
  float angvelz = msg->angular.z;
  float angle   = msg->linear.y; // using linear.y to send stepper angle
  rotate_stepper(angle);
  controlmotor(linvelx, angvelz, angle);
}

// --- Stepper Motor Control Function (RELATIVE MOVEMENT) ---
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

// --- Motor Control Function ---
void controlmotor(float linvelx, float angvelz, float angle) {
  // Compute speeds in range -255..255
  int lspeed = (int)(255.0f * constrain(linvelx - angvelz, -1.0f, 1.0f));
  int rspeed = (int)(255.0f * constrain(linvelx + angvelz, -1.0f, 1.0f));

  // Left motor
  if (lspeed >= 0) {
    digitalWrite(dirl, HIGH);
    ledcWrite(0, lspeed);
  } else {
    digitalWrite(dirl, LOW);
    ledcWrite(0, -lspeed);
  }

  // Right motor
  if (rspeed >= 0) {
    digitalWrite(dirr, HIGH);
    ledcWrite(1, rspeed);
  } else {
    digitalWrite(dirr, LOW);
    ledcWrite(1, -rspeed);
  }

  // --- Publish PWM feedback as Twist ---
  pwm_feedback_msg.linear.x = (double)lspeed;
  pwm_feedback_msg.angular.z = (double)rspeed;
  pwm_feedback_msg.linear.y = (double)angle; // Send back the angle command

  RCSOFTCHECK(rcl_publish(&pwm_feedback_publisher, &pwm_feedback_msg, NULL));
}

// --- Setup Function ---
void setup() {
  Serial.begin(115200);
  delay(500);

  // Pin setup (direction pins, LED, stepper pins)
  pinMode(dirl, OUTPUT);
  pinMode(dirr, OUTPUT);
  pinMode(ledb, OUTPUT);
  digitalWrite(ledb, LOW); // initial LED off

  // Stepper pins
  pinMode(DIR_PIN, OUTPUT);
  pinMode(STEP_PIN, OUTPUT);
  pinMode(ENABLE_PIN, OUTPUT);
  
  // PWM setup (ESP32 LEDC)
  // channel 0 -> left motor, channel 1 -> right motor, 8-bit resolution, 5kHz
  ledcSetup(0, 5000, 8);
  ledcAttachPin(pwml, 0);
  ledcWrite(0, 0);

  ledcSetup(1, 5000, 8);
  ledcAttachPin(pwmr, 1);
  ledcWrite(1, 0);

  // micro-ROS init
  set_microros_transports();
  allocator = rcl_get_default_allocator();
  RCCHECK(rclc_support_init(&support, 0, NULL, &allocator));
  RCCHECK(rclc_node_init_default(&node, "Teleop", "", &support));

  // --- Initialize Twist messages to a known state ---
  geometry_msgs__msg__Twist__init(&cmd_msg);
  geometry_msgs__msg__Twist__init(&pwm_feedback_msg);

  // --- Subscriber ---
  RCCHECK(rclc_subscription_init_default(
    &subscriber,
    &node,
    ROSIDL_GET_MSG_TYPE_SUPPORT(geometry_msgs, msg, Twist),
    "/cmd_vel1"
  ));

  // --- PWM Feedback Publisher ---
  RCCHECK(rclc_publisher_init_default(
    &pwm_feedback_publisher,
    &node,
    ROSIDL_GET_MSG_TYPE_SUPPORT(geometry_msgs, msg, Twist),
    "/pwm_feedback1"
  ));

  // --- Executor ---
  RCCHECK(rclc_executor_init(&executor, &support.context, 1, &allocator));
  RCCHECK(rclc_executor_add_subscription(&executor, &subscriber, &cmd_msg, &subscription_callback, ON_NEW_DATA));

  Serial.println("ROS2 Motor Controller Ready!");
}

// --- Loop Function ---
void loop() {
  // spin executor briefly (10 ms converted to ns)
  rclc_executor_spin_some(&executor, RCL_MS_TO_NS(10));
  
  // Small delay to yield
  delay(10);
}