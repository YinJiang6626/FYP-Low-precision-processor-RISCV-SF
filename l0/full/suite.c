/* The host build checks scalar C only; the RV32 build additionally executes RTL. */
#include "reference.h"
#include "vectors.h"
#ifdef L0_HOST
#include <stdio.h>
#else
#include "intrinsics.h"
uint32_t lp_execute(unsigned,uint32_t,uint32_t,uint32_t,const int32_t *);
#endif
#define SIGNATURE_WORDS (8+LP_FORM_COUNT*5+10+90+1)
volatile uint32_t signature[SIGNATURE_WORDS] __attribute__((section(".signature"),aligned(4)));
static int8_t input_a[4099],input_b[4099],unpacked[4099];
static uint32_t packed_a[1025],packed_b[1025];
static int32_t thresholds[32] __attribute__((aligned(64)));
static uint32_t cursor,failures;
#ifndef L0_HOST
static volatile uint32_t sink;
#endif
typedef struct { uint32_t count,bad,first,actual,expected; } group;
static uint32_t hash(uint32_t h,uint32_t v) { return ((h<<5)|(h>>27))^v; }
static void record(group *g,uint32_t actual,uint32_t expected,int extra_bad) {
  ++g->count;
  if (actual!=expected || extra_bad) { if(!g->bad) g->first=g->count; ++g->bad; ++failures; }
  g->actual=hash(g->actual,actual);g->expected=hash(g->expected,expected);
}
static void finish(const group *g) {
  signature[cursor++]=g->count;signature[cursor++]=g->bad;signature[cursor++]=g->first;
  signature[cursor++]=g->actual;signature[cursor++]=g->expected;
}
static uint32_t next(uint32_t *state) {
  uint32_t x=*state;x^=x<<13;x^=x>>17;x^=x<<5;return *state=x;
}
static void data(unsigned w,uint32_t n) {
  uint32_t state=20261219u^(w<<16)^n;
  for(uint32_t i=0;i<n;++i) {
    input_a[i]=(int8_t)lp_lane(next(&state),0,w);
    input_b[i]=(int8_t)lp_lane(next(&state),0,w);
  }
}
static void init_tables(unsigned w,unsigned variant) {
  unsigned n=(1u<<w)-1;
  for(unsigned ch=0;ch<2;++ch) for(unsigned i=0;i<16;++i) {
    int32_t v=0;
    if(variant==0) v=(int32_t)i-(int32_t)(n/2);
    if(variant==1) v=ch ? 5:0;
    if(variant==2) v=i==0 ? -32768:i==n-1 ? 32767:ch ? 1:0;
    if(variant==3) v=(int32_t)((ch ? 3:2)*i)-(int32_t)n+(int32_t)ch;
    thresholds[ch*16+i]=v;
  }
}
static void instructions(void) {
  for(unsigned f=0;f<LP_FORM_COUNT;++f) {
    const lp_form *form=&lp_forms[f];group g={0};
    for(unsigned j=0;j<form->count;++j) {
      const lp_vector *v=&lp_vectors[form->start+j];uint32_t ref;
      if(form->op==LP_QNT) {init_tables(form->w,v->acc);ref=lp_quant_reference(form->w,v->a,thresholds);}
      else ref=lp_reference(form->op,form->w,form->scalar,v->a,v->b,v->acc);
#ifdef L0_HOST
      uint32_t result=ref;
#else
      uint32_t result=lp_execute(f,v->a,v->b,v->acc,thresholds);
#endif
      record(&g,result,v->expected,ref!=v->expected);
    }
    finish(&g);
  }
}
static void packing(void) {
  group g={0};const unsigned widths[]={8,4,2};
  for(unsigned k=0;k<3;++k) {
    unsigned w=widths[k],lanes=32/w;
    for(unsigned lane=0;lane<lanes;++lane) for(unsigned code=0;code<(1u<<w);++code) {
      for(unsigned j=0;j<lanes;++j) input_a[j]=0;
      input_a[lane]=(int8_t)lp_lane(code,0,w);
      uint32_t out[3]={0xdeadbeef,0,0xdeadbeef};
      int bad=lp_pack(input_a,lanes,w,&out[1]) || lp_unpack(&out[1],lanes,w,unpacked);
      for(unsigned j=0;j<lanes;++j) bad|=unpacked[j]!=input_a[j];
      bad|=out[0]!=0xdeadbeef || out[2]!=0xdeadbeef;
      record(&g,out[1],code<<(lane*w),bad);
    }
  }
  const int8_t a8[]={1,-2,3,-4},a4[]={1,2,3,4,-1,-2,-3,-4};
  lp_pack(a8,4,8,packed_a);record(&g,packed_a[0],0xfc03fe01,0);
  lp_pack(a4,8,4,packed_a);record(&g,packed_a[0],0xcdef4321,0);
  for(unsigned i=0;i<16;++i) input_a[i]=-1;
  lp_pack(input_a,16,2,packed_a);record(&g,packed_a[0],0xffffffff,0);
  packed_a[0]=0x11223344;
  record(&g,0,0,lp_pack(input_a,1,3,packed_a)!=-1 || packed_a[0]!=0x11223344);
  input_a[0]=8;record(&g,0,0,lp_pack(input_a,1,4,packed_a)!=-1 || packed_a[0]!=0x11223344);
  input_a[0]=-3;record(&g,0,0,lp_pack(input_a,1,2,packed_a)!=-1 || packed_a[0]!=0x11223344);
  record(&g,0,0,lp_pack(0,0,4,0)!=0);
  record(&g,0,0,lp_unpack(0,0,4,0)!=0);
  record(&g,0,0,lp_pack(0,1,4,packed_a)!=-1);
  record(&g,0,0,lp_unpack(0,1,4,unpacked)!=-1);
  finish(&g);
}
static void kernels(void) {
  group g={0};const unsigned widths[]={8,4,2};
  const uint32_t accs[]={0,0x7fffffff,0x80000000};
  for(unsigned k=0;k<3;++k) for(unsigned l=0;l<sizeof(lp_lengths)/sizeof(lp_lengths[0]);++l) {
    unsigned w=widths[k];uint32_t n=lp_lengths[l];data(w,n);
    int bad=lp_pack(input_a,n,w,packed_a) || lp_pack(input_b,n,w,packed_b) || lp_unpack(packed_a,n,w,unpacked);
    for(uint32_t i=0;i<n;++i) bad|=unpacked[i]!=input_a[i];
    /* Poison padding to prove scalar tail never consumes out-of-range lanes. */
    unsigned lanes=32/w;
    if(n%lanes) {uint32_t poison=0xffffffffu<<((n%lanes)*w);packed_a[n/lanes]|=poison;packed_b[n/lanes]|=poison;}
    for(unsigned j=0;j<3;++j) {
      uint32_t ref=lp_dot_scalar(input_a,input_b,n,accs[j]);
#ifdef L0_HOST
      uint32_t result=ref,prepared=ref;
#else
      uint32_t result=lp_dot_packed(packed_a,packed_b,n,w,accs[j]);
      uint32_t prepared=lp_dot_prepare(input_a,input_b,n,w,accs[j]);
#endif
      record(&g,result,ref,bad || prepared!=ref);
    }
  }
  finish(&g);
}
static void benchmarks(void) {
  const unsigned widths[]={8,4,2};
  for(unsigned k=0;k<3;++k) {
    unsigned w=widths[k];data(w,1025);lp_pack(input_a,1025,w,packed_a);lp_pack(input_b,1025,w,packed_b);
#ifndef L0_HOST
    sink=lp_dot_scalar(input_a,input_b,1025,0);
    sink=lp_dot_packed(packed_a,packed_b,1025,w,0);
    sink=lp_dot_prepare(input_a,input_b,1025,w,0);
#endif
    for(unsigned trial=0;trial<3;++trial) {
      uint32_t empty=0,scalar=0,packed=0,prepare=0,r0,r1,r2;
#ifdef L0_HOST
      r0=r1=r2=lp_dot_scalar(input_a,input_b,1025,0);
#else
      uint64_t t=lp_cycles(),end=lp_cycles();empty=(uint32_t)(end-t);
      t=lp_cycles();r0=lp_dot_scalar(input_a,input_b,1025,0);end=lp_cycles();scalar=(uint32_t)(end-t);failures+=(end-t)>0xffffffffu;sink=r0;
      t=lp_cycles();r1=lp_dot_packed(packed_a,packed_b,1025,w,0);end=lp_cycles();packed=(uint32_t)(end-t);failures+=(end-t)>0xffffffffu;sink=r1;
      t=lp_cycles();r2=lp_dot_prepare(input_a,input_b,1025,w,0);end=lp_cycles();prepare=(uint32_t)(end-t);failures+=(end-t)>0xffffffffu;sink=r2;
#endif
      if(r0!=r1 || r0!=r2) ++failures;
      const uint32_t values[]={w,1025,trial,r0,r1,r2,empty,scalar,packed,prepare};
      for(unsigned i=0;i<10;++i) signature[cursor++]=values[i];
    }
  }
}
int main(void) {
  cursor=8;failures=0;
  instructions();uint32_t pack_offset=cursor;packing();uint32_t kernel_offset=cursor;kernels();benchmarks();
  signature[0]=0x4c304655;signature[1]=1;signature[2]=LP_FORM_COUNT;signature[3]=LP_VECTOR_COUNT;
  signature[4]=signature[pack_offset];signature[5]=signature[kernel_offset];signature[6]=9;signature[7]=failures;
  signature[cursor++]=failures ? 0x4641494c:0x50415353;
  if(cursor!=SIGNATURE_WORDS) ++failures;
#ifdef L0_HOST
  printf("{\"scope\":\"native scalar C oracle and packing\",\"status\":\"%s\",\"instruction_vectors\":%u,\"packing_checks\":%u,\"kernel_cases\":%u,\"failures\":%u}\n",
         failures ? "FAIL":"PASS",LP_VECTOR_COUNT,signature[4],signature[5],failures);
#endif
  return failures ? 2:0;
}
