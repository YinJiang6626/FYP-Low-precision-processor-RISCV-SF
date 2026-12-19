#ifndef L0_REFERENCE_H
#define L0_REFERENCE_H
#include <stdint.h>
enum lp_op { LP_ADD, LP_SUB, LP_AVG, LP_AVGU, LP_MIN, LP_MINU,
  LP_MAX, LP_MAXU, LP_SRL, LP_SRA, LP_SLL, LP_ABS, LP_DOTUP,
  LP_DOTUSP, LP_DOTSP, LP_SDOTUP, LP_SDOTUSP, LP_SDOTSP, LP_QNT };
int32_t lp_lane(uint32_t word, unsigned lane, unsigned width);
/* Width is 2, 4 or 8; invalid inputs return -1 without writing output. */
int lp_pack(const int8_t *input, uint32_t n, unsigned width, uint32_t *output);
int lp_unpack(const uint32_t *input, uint32_t n, unsigned width, int8_t *output);
uint32_t lp_reference(unsigned op, unsigned width, unsigned scalar,
                      uint32_t a, uint32_t b, uint32_t acc);
uint32_t lp_quant_reference(unsigned width, uint32_t activation, const int32_t *tables);
uint32_t lp_dot_scalar(const int8_t *a, const int8_t *b, uint32_t n, uint32_t acc);
#endif
