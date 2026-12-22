#include "teleop.hpp"

int main(int argc, char ** argv)
{
  return varuna::run_teleop(argc, argv, "nuc_dual_ps4_node", varuna::nuc_arm);
}
