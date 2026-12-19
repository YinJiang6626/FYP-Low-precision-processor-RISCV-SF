#ifndef L0_INTRINSICS_H
#define L0_INTRINSICS_H
#include <stdint.h>
#include "xpulpnn.h"
/* Existing XPULP byte instructions, distinct from new .n/.c forms. */
static inline uint32_t lp_dot8(uint32_t a, uint32_t b) {
  uint32_t r;
  __asm__(".insn r 0x7b, 1, 72, %0, %1, %2" : "=r"(r) : "r"(a), "r"(b));
  return r;
}
static inline uint32_t lp_sdot8(uint32_t acc, uint32_t a, uint32_t b) {
  __asm__(".insn r 0x7b, 1, 84, %0, %1, %2" : "+r"(acc) : "r"(a), "r"(b));
  return acc;
}
static inline uint32_t lp_sdot(unsigned w, uint32_t acc, uint32_t a, uint32_t b) {
  if (w==8) return lp_sdot8(acc,a,b);
  if (w==4) return xpulpnn_sdotsp_n(acc,a,b);
  return xpulpnn_sdotsp_c(acc,a,b);
}
static inline uint64_t lp_cycles(void) {
  uint32_t hi,lo,again;
  __asm__ volatile("" ::: "memory");
  do {
    __asm__ volatile("rdcycleh %0\nrdcycle %1\nrdcycleh %2"
                     : "=&r"(hi), "=&r"(lo), "=&r"(again) :: "memory");
  } while (hi != again);
  __asm__ volatile("" ::: "memory");
  return ((uint64_t)hi<<32)|lo;
}
uint32_t lp_dot_packed(const uint32_t *,const uint32_t *,uint32_t,unsigned,uint32_t);
uint32_t lp_dot_prepare(const int8_t *,const int8_t *,uint32_t,unsigned,uint32_t);
#endif
