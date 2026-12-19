/* Independent scalar C semantics. Unsigned accumulation defines modulo 2^32. */
#include "reference.h"
static int valid_width(unsigned w) { return w == 2 || w == 4 || w == 8; }
static int32_t sx(uint32_t x, unsigned w) {
  uint32_t mask = (1u << w) - 1;
  x &= mask;
  return x & (1u << (w - 1)) ? (int32_t)x - (int32_t)(1u << w) : (int32_t)x;
}
static int32_t asr(int32_t x, unsigned shift) {
  int32_t d = (int32_t)(1u << shift);
  return x < 0 ? -((-x + d - 1) / d) : x / d;
}
int32_t lp_lane(uint32_t word, unsigned lane, unsigned w) {
  return sx(word >> (lane * w), w);
}
int lp_pack(const int8_t *in, uint32_t n, unsigned w, uint32_t *out) {
  if (!valid_width(w) || (n && (!in || !out))) return -1;
  int32_t lo = -(int32_t)(1u << (w - 1)), hi = (int32_t)(1u << (w - 1)) - 1;
  for (uint32_t i = 0; i < n; ++i) if (in[i] < lo || in[i] > hi) return -1;
  unsigned lanes = 32 / w;
  for (uint32_t i = 0; i < n; i += lanes) {
    uint32_t v = 0;
    for (unsigned j = 0; j < lanes && j < n - i; ++j)
      v |= ((uint32_t)in[i+j] & ((1u << w) - 1)) << (j * w);
    out[i / lanes] = v;
  }
  return 0;
}
int lp_unpack(const uint32_t *in, uint32_t n, unsigned w, int8_t *out) {
  if (!valid_width(w) || (n && (!in || !out))) return -1;
  unsigned lanes = 32 / w;
  for (uint32_t i = 0; i < n; ++i) out[i] = (int8_t)lp_lane(in[i / lanes], i % lanes, w);
  return 0;
}
uint32_t lp_reference(unsigned op, unsigned w, unsigned scalar,
                      uint32_t a, uint32_t b, uint32_t acc) {
  uint32_t mask = (1u << w) - 1, result = op >= LP_SDOTUP ? acc : 0;
  for (unsigned lane = 0; lane < 32 / w; ++lane) {
    uint32_t x = (a >> (lane*w)) & mask;
    uint32_t y = (b >> (scalar ? 0 : lane*w)) & mask;
    int32_t s = sx(x,w), t = sx(y,w), v = 0;
    switch (op) {
      case LP_ADD: v = (int32_t)(x+y); break;
      case LP_SUB: v = (int32_t)x-(int32_t)y; break;
      case LP_AVG: v = asr(sx(x+y,w),1); break;
      case LP_AVGU: v = (int32_t)(((x+y)&mask)/2); break;
      case LP_MIN: v = s<t ? s:t; break;
      case LP_MINU: v = (int32_t)(x<y ? x:y); break;
      case LP_MAX: v = s>t ? s:t; break;
      case LP_MAXU: v = (int32_t)(x>y ? x:y); break;
      case LP_SRL: v = (int32_t)(x>>(y&(w-1))); break;
      case LP_SRA: v = asr(s,y&(w-1)); break;
      case LP_SLL: v = (int32_t)(x<<(y&(w-1))); break;
      case LP_ABS: v = s<0 ? -s:s; break;
      case LP_DOTUP: case LP_SDOTUP: v = (int32_t)(x*y); break;
      case LP_DOTUSP: case LP_SDOTUSP: v = (int32_t)x*t; break;
      case LP_DOTSP: case LP_SDOTSP: v = s*t; break;
      default: return 0;
    }
    if (op >= LP_DOTUP) result += (uint32_t)v;
    else result |= ((uint32_t)v & mask) << (lane*w);
  }
  return result;
}
uint32_t lp_quant_reference(unsigned w, uint32_t a, const int32_t *tables) {
  uint32_t result = 0, mask = (1u << w)-1;
  for (unsigned ch=0; ch<2; ++ch) {
    int32_t value = sx(a>>(ch*16),16);
    uint32_t rank = 0;
    for (unsigned i=0; i<mask; ++i) if (tables[ch*16+i] <= value) ++rank;
    result |= ((rank-(1u<<(w-1)))&mask) << (ch*w);
  }
  return result;
}
__attribute__((noinline))
uint32_t lp_dot_scalar(const int8_t *a, const int8_t *b, uint32_t n, uint32_t acc) {
  for (uint32_t i=0; i<n; ++i) acc += (uint32_t)((int32_t)a[i]*(int32_t)b[i]);
  return acc;
}
