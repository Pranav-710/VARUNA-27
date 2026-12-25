/* MICRO-ROS PUBLISHER FOR BNO085 COMPASS
   TILT COMPENSATED | LPF IMPLEMENTED
*/

#include <micro_ros_arduino.h>

#include <Wire.h>
#include <Adafruit_BNO08x.h>

#include <rcl/rcl.h>
#include <rcl/error_handling.h>
#include <rclc/rclc.h>
#include <rclc/executor.h>

#include <std_msgs/msg/int32.h>
#include <math.h>

/* ---------------- BNO085 ---------------- */
Adafruit_BNO08x bno08x;
sh2_SensorValue_t sensorValue;

// Surat declination (adjust if needed)
#define MAG_DECLINATION_DEG 0.6

/* ---------------- micro-ROS ---------------- */
rcl_publisher_t publisher;
std_msgs__msg__Int32 heading_msg;

rclc_executor_t executor;
rclc_support_t support;
rcl_allocator_t allocator;
rcl_node_t node;
rcl_timer_t timer;

#define LED_PIN 2

#define RCCHECK(fn) { rcl_ret_t rc = fn; if (rc != RCL_RET_OK) error_loop(); }
#define RCSOFTCHECK(fn) { rcl_ret_t rc = fn; if (rc != RCL_RET_OK) {} }

void error_loop()
{
  while (1) {
    digitalWrite(LED_PIN, !digitalRead(LED_PIN));
    delay(100);
  }
}

/* ---------------- LPF ---------------- */
float thrust_accuracy = 0.9;
float prev_heading = 0.0;
bool filter_initialized = false;

/* ---------------- Timer Callback ---------------- */
void timer_callback(rcl_timer_t * timer, int64_t last_call_time)
{
  RCLC_UNUSED(last_call_time);
  if (timer == NULL) return;

  if (!bno08x.getSensorEvent(&sensorValue)) return;

  if (sensorValue.sensorId != SH2_ROTATION_VECTOR) return;

  /* Quaternion */
  float qw = sensorValue.un.rotationVector.real;
  float qx = sensorValue.un.rotationVector.i;
  float qy = sensorValue.un.rotationVector.j;
  float qz = sensorValue.un.rotationVector.k;

  /* Quaternion → yaw (CCW math yaw) */
  float yaw = atan2(
    2.0f * (qw * qz + qx * qy),
    1.0f - 2.0f * (qy * qy + qz * qz)
  );

  float yawDeg = yaw * 180.0 / PI;
  if (yawDeg < 0) yawDeg += 360.0;

  /* Convert to compass CW heading */
  float current_heading = 360.0 - yawDeg;

  /* Magnetic declination */
  current_heading += MAG_DECLINATION_DEG;
  if (current_heading >= 360.0) current_heading -= 360.0;
  if (current_heading < 0) current_heading += 360.0;

  /* LPF */
  float filter_heading;
  if (!filter_initialized) {
    filter_heading = current_heading;
    filter_initialized = true;
  } else {
    filter_heading = thrust_accuracy * prev_heading +
                     (1.0 - thrust_accuracy) * current_heading;
  }

  prev_heading = filter_heading;

  heading_msg.data = (int32_t)filter_heading;
  RCSOFTCHECK(rcl_publish(&publisher, &heading_msg, NULL));
}

/* ---------------- Setup ---------------- */
void setup()
{
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, HIGH);

  Serial.begin(115200);
  Wire.begin();

  if (!bno08x.begin_I2C()) {
    Serial.println("BNO085 not detected!");
    error_loop();
  }

  /* IMPORTANT: use Rotation Vector (uses magnetometer) */
  bno08x.enableReport(SH2_ROTATION_VECTOR, 5000); // ~200 Hz internal

  set_microros_transports();
  delay(2000);

  allocator = rcl_get_default_allocator();

  RCCHECK(rclc_support_init(&support, 0, NULL, &allocator));
  RCCHECK(rclc_node_init_default(&node, "bno085_heading_node", "", &support));

  RCCHECK(rclc_publisher_init_default(
    &publisher,
    &node,
    ROSIDL_GET_MSG_TYPE_SUPPORT(std_msgs, msg, Int32),
    "/imu_data"));

  RCCHECK(rclc_timer_init_default(
    &timer,
    &support,
    RCL_MS_TO_NS(50),   // 20 Hz publish
    timer_callback));

  RCCHECK(rclc_executor_init(&executor, &support.context, 1, &allocator));
  RCCHECK(rclc_executor_add_timer(&executor, &timer));
}

/* ---------------- Loop ---------------- */
void loop()
{
  RCSOFTCHECK(rclc_executor_spin_some(&executor, RCL_MS_TO_NS(100)));
}
