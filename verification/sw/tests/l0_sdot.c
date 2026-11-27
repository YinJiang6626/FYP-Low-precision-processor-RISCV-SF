#include <stdint.h>

#include "xpulpnn.h"

/*
 * Q4 lanes, least-significant nibble first:
 *   [1, 2, 3, 4, -1, -2, -3, -4] -> 0xCDEF4321
 * Their signed self-dot is 60; the SDOT accumulator starts at 5.
 */
__attribute__((section(".signature"), used))
volatile uint32_t l0_signature[2];

int main(void) {
  const uint32_t packed = 0xCDEF4321u;
  const uint32_t result = xpulpnn_sdotsp_n(5u, packed, packed);

  l0_signature[0] = result;
  l0_signature[1] = result == 65u ? 0x50415353u : 0x4641494cu;
  return result == 65u ? 0 : 1;
}
