#include <micro_ros_arduino.h>
#include <rcl/rcl.h>
#include <rclc/rclc.h>
#include <rcl/error_handling.h>
#include <rclc/executor.h>
#include <geometry_msgs/msg/twist.h>
#include <Arduino.h>

// --- Motor Pin Definitions ---
const int pwml = 16; // Left motor PWM
const int pwmr = 14; // Right motor PWM
const int dirl = 4;  // Left motor direction
const int dirr = 27; // Right motor direction
const int ledb = 2;  // LED for error indication

// --- ROS2 Structures ---
rcl_subscription_t subscriber;
rcl_publisher_t pwm_feedback_publisher;
rclc_executor_t executor;
rcl_allocator_t allocator;
rclc_support_t support;
rcl_node_t node;
geometry_msgs__msg__Twist cmd_msg;

// --- Globals for PWM feedback ---
volatile int current_left_pwm = 0;
volatile int current_right_pwm = 0;

// --- Error Handling Macros ---
#define RCCHECK(fn) { rcl_ret_t temp_rc = fn; if((temp_rc != RCL_RET_OK)){error_loop();}}
#define RCSOFTCHECK(fn) { rcl_ret_t temp_rc = fn; if((temp_rc != RCL_RET_OK)){}}

// --- Function Prototypes ---
void subscription_callback(const void *msgin);
void controlmotor(float linvelx, float angvelz);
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

// --- Callback for /cmd_vel1 ---
void subscription_callback(const void *msgin) {
  const geometry_msgs__msg__Twist *msg = (const geometry_msgs__msg__Twist *)msgin;

  float linvelx = msg->linear.x;
  float angvelz = msg->angular.z;

  controlmotor(linvelx, angvelz);
}

// --- Motor Control Function ---
void controlmotor(float linvelx, float angvelz) {
  int lspeed = 255 * constrain(linvelx - angvelz, -1.0, 1.0);
  int rspeed = 255 * constrain(linvelx + angvelz, -1.0, 1.0);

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

  // Update global PWM feedback values
  current_left_pwm = lspeed;
  current_right_pwm = rspeed;
}

// --- Setup Function ---
void setup() {
  Serial.begin(115200);

  // Pin setup
  pinMode(dirl, OUTPUT);
  pinMode(dirr, OUTPUT);
  pinMode(ledb, OUTPUT);
  digitalWrite(ledb, HIGH);

  // PWM setup
  ledcSetup(0, 5000, 8);
  ledcAttachPin(pwml, 0);
  ledcSetup(1, 5000, 8);
  ledcAttachPin(pwmr, 1);

  // micro-ROS init
  set_microros_transports();
  allocator = rcl_get_default_allocator();
  RCCHECK(rclc_support_init(&support, 0, NULL, &allocator));
  RCCHECK(rclc_node_init_default(&node, "teleop_node", "", &support));

  // --- Subscriber (/cmd_vel1) ---
  RCCHECK(rclc_subscription_init_default(
    &subscriber,
    &node,
    ROSIDL_GET_MSG_TYPE_SUPPORT(geometry_msgs, msg, Twist),
    "/cmd_vel1"
  ));

  // --- PWM Feedback Publisher (/pwm_feedback1) ---
  // Use best-effort QoS to prevent blocking/overwrite
  const rcl_publisher_options_t pub_opts = rcl_publisher_get_default_options();
  rcl_publisher_options_t best_effort_opts = pub_opts;
  best_effort_opts.qos.reliability = RMW_QOS_POLICY_RELIABILITY_BEST_EFFORT;
  best_effort_opts.qos.depth = 5;

  RCCHECK(rcl_publisher_init(
    &pwm_feedback_publisher,
    &node,
    ROSIDL_GET_MSG_TYPE_SUPPORT(geometry_msgs, msg, Twist),
    "/pwm_feedback1",
    &best_effort_opts
  ));

  // --- Executor ---
  RCCHECK(rclc_executor_init(&executor, &support.context, 1, &allocator));
  RCCHECK(rclc_executor_add_subscription(&executor, &subscriber, &cmd_msg, &subscription_callback, ON_NEW_DATA));
}

// --- Loop Function ---
unsigned long last_pub_time = 0;
const unsigned long PUB_INTERVAL_MS = 100;  // 10 Hz feedback

void loop() {
  // Process ROS subscriptions
  rclc_executor_spin_some(&executor, RCL_MS_TO_NS(10));

  // Publish PWM feedback at fixed rate
  if (millis() - last_pub_time >= PUB_INTERVAL_MS) {
    geometry_msgs__msg__Twist feedback_msg;
    feedback_msg.linear.x = current_left_pwm;
    feedback_msg.angular.z = current_right_pwm;

    // Publish feedback
    RCSOFTCHECK(rcl_publish(&pwm_feedback_publisher, &feedback_msg, NULL));
    last_pub_time = millis();
  }
}
