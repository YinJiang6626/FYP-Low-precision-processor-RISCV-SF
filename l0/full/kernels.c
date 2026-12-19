#include "reference.h"
#include "intrinsics.h"
__attribute__((noinline))
uint32_t lp_dot_packed(const uint32_t *a,const uint32_t *b,uint32_t n,unsigned w,uint32_t acc) {
  unsigned lanes=32/w;
  uint32_t full=n/lanes;
  for (uint32_t i=0;i<full;++i) acc=lp_sdot(w,acc,a[i],b[i]);
  /* The partial final word is unpacked; padding is never treated as live input. */
  for (unsigned i=0;i<n%lanes;++i)
    acc+=(uint32_t)(lp_lane(a[full],i,w)*lp_lane(b[full],i,w));
  return acc;
}
__attribute__((noinline))
uint32_t lp_dot_prepare(const int8_t *a,const int8_t *b,uint32_t n,unsigned w,uint32_t acc) {
  unsigned lanes=32/w;
  uint32_t i=0,mask=(1u<<w)-1;
  for (;n-i>=lanes;i+=lanes) {
    uint32_t av=0,bv=0;
    for (unsigned j=0;j<lanes;++j) {
      av|=((uint32_t)a[i+j]&mask)<<(j*w);
      bv|=((uint32_t)b[i+j]&mask)<<(j*w);
    }
    acc=lp_sdot(w,acc,av,bv);
  }
  for (;i<n;++i) acc+=(uint32_t)((int32_t)a[i]*(int32_t)b[i]);
  return acc;
}
