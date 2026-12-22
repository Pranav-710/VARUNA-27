#include "teleop.hpp"

int main(int argc, char ** argv)
{
  return varuna::run_teleop(argc, argv, "dual_ps4_node", varuna::combined_arm);
}
