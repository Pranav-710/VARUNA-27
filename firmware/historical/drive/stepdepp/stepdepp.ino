#include <micro_ros_arduino.h>
#include <rcl/rcl.h>
#include <rclc/rclc.h>
#include <rcl/error_handling.h>
#include <rclc/executor.h>
#include <geometry_msgs/msg/twist.h>
#include <Arduino.h>
#include <esp_timer.h>

// --- Configuration ---
#define DEBUG_ENABLED 1

#if DEBUG_ENABLED
  #define DEBUG_PRINT(...) Serial.print(__VA_ARGS__)
  #define DEBUG_PRINTLN(...) Serial.println(__VA_ARGS__)
#else
  #define DEBUG_PRINT(...)
  #define DEBUG_PRINTLN(...)
#endif

// --- Motor Pin Definitions ---
const int PWML = 16;       // Left motor PWM pin
const int PWMR = 13;       // Right motor PWM pin
const int DIRL = 4;        // Left motor direction
const int DIRR = 12;       // Right motor direction
const int LEDB = 2;        // LED for error indication

// Stepper motor pins
const int DIR_PIN = 18;
const int STEP_PIN = 19;
const int ENABLE_PIN = 5;

// --- Constants ---
const float STEPS_PER_REV = 6400.0f;  // 1/8 microstepping
const float DEG_PER_STEP = 360.0f / STEPS_PER_REV;
const int MAX_PWM = 255;
const int MIN_PWM = 0;
const unsigned long COMMAND_TIMEOUT_MS = 1000;  // Stop motors if no command for 1s
const unsigned long STEP_DELAY_US = 800;        // Stepper step delay

// --- ROS2 Structures ---
rcl_subscription_t subscriber;
rcl_publisher_t pwm_feedback_publisher;
rclc_executor_t executor;
rcl_allocator_t allocator;
rclc_support_t support;
rcl_node_t node;
geometry_msgs__msg__Twist cmd_msg;
geometry_msgs__msg__Twist pwm_feedback_msg;

// --- Global Variables ---
volatile bool stepper_moving = false;
volatile int32_t steps_remaining = 0;
volatile int8_t step_state = 0;
volatile uint64_t last_step_time = 0;
volatile uint64_t last_command_time = 0;
float current_stepper_angle = 0.0f;  // Track absolute position

// --- Error Handling Macros ---
#define RCCHECK(fn) { \
  rcl_ret_t temp_rc = fn; \
  if((temp_rc != RCL_RET_OK)){ \
    DEBUG_PRINTLN("ROS Error: " #fn); \
    error_loop(); \
  } \
}

#define RCSOFTCHECK(fn) { \
  rcl_ret_t temp_rc = fn; \
  if((temp_rc != RCL_RET_OK)){ \
    DEBUG_PRINTLN("ROS Warning: " #fn); \
  } \
}

// --- Function Prototypes ---
void subscription_callback(const void *msgin);
void control_motors(float linear_x, float angular_z);
void set_motor_pwm(int pwm_channel, int dir_pin, int speed);
void rotate_stepper_absolute(float target_angle);
void rotate_stepper_relative(float angle);
void stepper_isr(void* arg);
void error_loop();
void stop_all_motors();
bool initialize_ros();

// --- Hardware Timer for Stepper ---
hw_timer_t* stepper_timer = NULL;
portMUX_TYPE timerMux = portMUX_INITIALIZER_UNLOCKED;

// --- Interrupt Service Routine for Stepper ---
void IRAM_ATTR stepper_isr() {
  portENTER_CRITICAL_ISR(&timerMux);
  
  if (stepper_moving && steps_remaining > 0) {
    step_state = !step_state;
    digitalWrite(STEP_PIN, step_state);
    
    if (step_state == LOW) {  // Count on falling edge
      steps_remaining--;
      if (steps_remaining == 0) {
        stepper_moving = false;
        timerAlarmDisable(stepper_timer);
      }
    }
  }
  portEXIT_CRITICAL_ISR(&timerMux);
}

// --- Error Loop ---
void IRAM_ATTR error_loop() {
  stop_all_motors();
  timerDetachInterrupt(stepper_timer);
  
  while (1) {
    digitalWrite(LEDB, !digitalRead(LEDB));
    delay(100);
  }
}

// --- Stop All Motors ---
void stop_all_motors() {
  ledcWrite(0, 0);  // Left motor
  ledcWrite(1, 0);  // Right motor
  digitalWrite(ENABLE_PIN, HIGH);  // Disable stepper
}

// --- Set Individual Motor PWM ---
void set_motor_pwm(int pwm_channel, int dir_pin, int speed) {
  speed = constrain(speed, -MAX_PWM, MAX_PWM);
  
  if (speed >= 0) {
    digitalWrite(dir_pin, HIGH);
    ledcWrite(pwm_channel, speed);
  } else {
    digitalWrite(dir_pin, LOW);
    ledcWrite(pwm_channel, -speed);
  }
}

// --- Motor Control Function ---
void control_motors(float linear_x, float angular_z) {
  // Compute speeds using differential drive kinematics
  int lspeed = (int)(MAX_PWM * constrain(linear_x - angular_z, -1.0f, 1.0f));
  int rspeed = (int)(MAX_PWM * constrain(linear_x + angular_z, -1.0f, 1.0f));
  
  set_motor_pwm(0, DIRL, lspeed);
  set_motor_pwm(1, DIRR, rspeed);
  
  // Update feedback message
  pwm_feedback_msg.linear.x = (double)lspeed;
  pwm_feedback_msg.angular.z = (double)rspeed;
  pwm_feedback_msg.linear.y = current_stepper_angle;  // Current stepper angle
  
  RCSOFTCHECK(rcl_publish(&pwm_feedback_publisher, &pwm_feedback_msg, NULL));
}

// --- Stepper Control Functions ---
void rotate_stepper_relative(float angle) {
  rotate_stepper_absolute(current_stepper_angle + angle);
}

void rotate_stepper_absolute(float target_angle) {
  portENTER_CRITICAL(&timerMux);
  
  // Calculate shortest path
  float delta = target_angle - current_stepper_angle;
  if (delta > 180.0f) delta -= 360.0f;
  if (delta < -180.0f) delta += 360.0f;
  
  int dir = (delta >= 0) ? HIGH : LOW;
  digitalWrite(DIR_PIN, dir);
  
  steps_remaining = (int32_t)(fabsf(delta) / DEG_PER_STEP + 0.5f);  // Round to nearest step
  stepper_moving = (steps_remaining > 0);
  
  if (stepper_moving) {
    digitalWrite(ENABLE_PIN, LOW);  // Enable stepper
    current_stepper_angle += (delta >= 0 ? 1 : -1) * steps_remaining * DEG_PER_STEP;
    timerAlarmEnable(stepper_timer);
  }
  
  portEXIT_CRITICAL(&timerMux);
}

// --- ROS Subscription Callback ---
void subscription_callback(const void *msgin) {
  const geometry_msgs__msg__Twist *msg = (const geometry_msgs__msg__Twist *)msgin;
  
  // Apply deadzone to prevent drift from small values
  float linvelx = (fabs(msg->linear.x) < 0.01f) ? 0.0f : msg->linear.x;
  float angvelz = (fabs(msg->angular.z) < 0.01f) ? 0.0f : msg->angular.z;
  float angle = msg->linear.y;  // Stepper angle command
  
  // Update command timestamp
  last_command_time = millis();
  
  // Control stepper if angle is provided (non-zero)
  if (fabs(angle) > 0.01f) {
    rotate_stepper_relative(angle);
  }
  
  // Control DC motors
  control_motors(linvelx, angvelz);
  
  #if DEBUG_ENABLED
    DEBUG_PRINT("Cmd: L=");
    DEBUG_PRINT(linvelx);
    DEBUG_PRINT(", A=");
    DEBUG_PRINT(angvelz);
    DEBUG_PRINT(", Angle=");
    DEBUG_PRINTLN(angle);
  #endif
}

// --- Initialize ROS ---
bool initialize_ros() {
  DEBUG_PRINTLN("Initializing micro-ROS...");
  
  // Wait for ROS2 agent
  for (int attempt = 0; attempt < 20; attempt++) {
    if (rmw_uros_ping_agent(100, 1) == RMW_RET_OK) {
      DEBUG_PRINTLN("ROS2 agent found");
      break;
    }
    DEBUG_PRINT(".");
    delay(100);
  }
  
  allocator = rcl_get_default_allocator();
  
  // Initialize support
  if (rclc_support_init(&support, 0, NULL, &allocator) != RCL_RET_OK) {
    DEBUG_PRINTLN("Failed to initialize ROS support");
    return false;
  }
  
  // Initialize node
  if (rclc_node_init_default(&node, "motor_controller", "", &support) != RCL_RET_OK) {
    DEBUG_PRINTLN("Failed to initialize ROS node");
    return false;
  }
  
  // Initialize messages
  geometry_msgs__msg__Twist__init(&cmd_msg);
  geometry_msgs__msg__Twist__init(&pwm_feedback_msg);
  
  // Create subscriber
  if (rclc_subscription_init_default(
    &subscriber,
    &node,
    ROSIDL_GET_MSG_TYPE_SUPPORT(geometry_msgs, msg, Twist),
    "/cmd_vel1") != RCL_RET_OK) {
    DEBUG_PRINTLN("Failed to create subscriber");
    return false;
  }
  
  // Create publisher
  if (rclc_publisher_init_default(
    &pwm_feedback_publisher,
    &node,
    ROSIDL_GET_MSG_TYPE_SUPPORT(geometry_msgs, msg, Twist),
    "/motor_feedback") != RCL_RET_OK) {
    DEBUG_PRINTLN("Failed to create publisher");
    return false;
  }
  
  // Create executor
  if (rclc_executor_init(&executor, &support.context, 1, &allocator) != RCL_RET_OK) {
    DEBUG_PRINTLN("Failed to create executor");
    return false;
  }
  
  // Add subscription to executor
  if (rclc_executor_add_subscription(&executor, &subscriber, &cmd_msg, 
                                     &subscription_callback, ON_NEW_DATA) != RCL_RET_OK) {
    DEBUG_PRINTLN("Failed to add subscription");
    return false;
  }
  
  DEBUG_PRINTLN("ROS initialization complete");
  return true;
}

// --- Setup Function ---
void setup() {
  Serial.begin(115200);
  delay(1000);
  DEBUG_PRINTLN("\n=== Motor Controller Starting ===");
  
  // Initialize GPIO pins
  pinMode(DIRL, OUTPUT);
  pinMode(DIRR, OUTPUT);
  pinMode(LEDB, OUTPUT);
  digitalWrite(LEDB, LOW);
  
  // Stepper pins
  pinMode(DIR_PIN, OUTPUT);
  pinMode(STEP_PIN, OUTPUT);
  pinMode(ENABLE_PIN, OUTPUT);
  digitalWrite(ENABLE_PIN, HIGH);  // Disable stepper initially
  digitalWrite(DIR_PIN, LOW);
  digitalWrite(STEP_PIN, LOW);
  
  // PWM setup
  ledcSetup(0, 5000, 8);  // Channel 0, 5kHz, 8-bit resolution
  ledcAttachPin(PWML, 0);
  ledcWrite(0, 0);
  
  ledcSetup(1, 5000, 8);  // Channel 1
  ledcAttachPin(PWMR, 1);
  ledcWrite(1, 0);
  
  // Initialize hardware timer for stepper
  stepper_timer = timerBegin(0, 80, true);  // Timer 0, prescaler 80 (1MHz), count up
  timerAttachInterrupt(stepper_timer, &stepper_isr, true);
  timerAlarmWrite(stepper_timer, STEP_DELAY_US, true);  // Auto-reload
  timerAlarmEnable(stepper_timer);
  
  // Initialize micro-ROS transports
  set_microros_transports();
  
  // Initialize ROS with retry
  bool ros_initialized = false;
  for (int attempt = 0; attempt < 5; attempt++) {
    if (initialize_ros()) {
      ros_initialized = true;
      break;
    }
    DEBUG_PRINTLN("Retrying ROS initialization...");
    delay(1000);
  }
  
  if (!ros_initialized) {
    DEBUG_PRINTLN("Failed to initialize ROS after multiple attempts");
    error_loop();
  }
  
  // Initialize timing
  last_command_time = millis();
  
  DEBUG_PRINTLN("=== Motor Controller Ready ===");
  digitalWrite(LEDB, HIGH);  // Indicate ready state
  delay(100);
  digitalWrite(LEDB, LOW);
}

// --- Main Loop ---
void loop() {
  static uint64_t last_loop_time = 0;
  uint64_t current_time = millis();
  
  // Process ROS messages
  rclc_executor_spin_some(&executor, RCL_MS_TO_NS(10));
  
  // Safety timeout - stop motors if no command received
  if (current_time - last_command_time > COMMAND_TIMEOUT_MS) {
    stop_all_motors();
    if (current_time - last_loop_time > 1000) {
      DEBUG_PRINTLN("Command timeout - motors stopped");
      last_loop_time = current_time;
    }
  }
  
  // Simple watchdog - toggle LED if ROS is alive
  static uint64_t last_led_toggle = 0;
  if (current_time - last_led_toggle > 5000) {  // Every 5 seconds
    digitalWrite(LEDB, !digitalRead(LEDB));
    last_led_toggle = current_time;
  }
  
  // Minimal delay to prevent watchdog trigger
  delay(1);
}